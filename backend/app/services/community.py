"""交流社区服务：帖子 / 评论读写与隐式审核。

写入前统一调用 `moderation_service.moderate_text`：
- allow → 直接发布（PUBLISHED）；
- flag → 写入但进入待审核（PENDING），仅作者本人可见，列表中带 `status`；
- block → 抛 80003，内容不落库；审核记录已独立提交，仍可追溯。

作者本人可见性：自己的 `PENDING` 与 `REMOVED` 帖子/评论会额外返回，
并带 `review`（最近一次人工处置的动作、理由与时间），避免被驳回后静默消失；
他人的待审 / 已下架内容仍然完全不可见。
"""

from __future__ import annotations

import re
import uuid

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models import (
    CommunityComment,
    CommunityCommentLike,
    CommunityPost,
    CommunityPostLike,
    StudentProfile,
    User,
)
from app.services import moderation as moderation_service
from app.services.moderation import latest_reviews, review_payload
from app.services.profile import resolve_school_name
from app.utils.context import iso_now

STATUS_PUBLISHED = "PUBLISHED"
STATUS_PENDING = "PENDING"
STATUS_REMOVED = "REMOVED"


def _display_time(value) -> str:
    """社区沿用前端样本的 `YYYY-MM-DD HH:mm`（CST）展示格式。"""
    return iso_now(value).replace("T", " ")[:16]


def _summary(body: str, limit: int = 80) -> str:
    return re.sub(r"\s+", " ", body or "").strip()[:limit]


def _author_payload(user: User | None, profile: StudentProfile | None) -> dict:
    name = (user.nickname if user else "") or "匿名用户"
    return {
        "name": name,
        # 学校只认注册邀请码写入的 users.school_code 映射值，历史画像文本仅兜底
        "school": resolve_school_name(user, profile),
        "avatarText": name[:1],
    }


async def _author_map(db: AsyncSession, user_ids: set[str]) -> dict[str, dict]:
    if not user_ids:
        return {}
    users = {
        item.id: item
        for item in (await db.scalars(select(User).where(User.id.in_(user_ids)))).all()
    }
    profiles = {
        item.user_id: item
        for item in (
            await db.scalars(
                select(StudentProfile).where(StudentProfile.user_id.in_(user_ids))
            )
        ).all()
    }
    return {
        user_id: _author_payload(users.get(user_id), profiles.get(user_id))
        for user_id in user_ids
    }


def _post_payload(
    post: CommunityPost,
    author: dict,
    *,
    include_body: bool = False,
    replies: list[dict] | None = None,
    review: dict | None = None,
    liked_by_me: bool = False,
) -> dict:
    payload = {
        "id": post.id,
        "title": post.title,
        "author": author,
        "tags": list(post.tags or []),
        "createdAt": _display_time(post.created_at),
        "repliesCount": post.reply_count,
        "likes": post.like_count,
        "likedByMe": liked_by_me,
        "summary": _summary(post.body),
        "status": post.status,
        "review": review,
    }
    if include_body:
        payload["body"] = post.body
    if replies is not None:
        payload["replies"] = replies
    return payload


async def _liked_post_ids(
    db: AsyncSession, user_id: str | None, post_ids: list[str]
) -> set[str]:
    """当前用户在这批帖子里点过赞的 ID 集合；未登录或空列表时为空。

    一次 `IN` 查询覆盖整页，避免逐条判断产生 N+1。
    """
    if not user_id or not post_ids:
        return set()
    rows = await db.scalars(
        select(CommunityPostLike.post_id).where(
            CommunityPostLike.user_id == user_id,
            CommunityPostLike.post_id.in_(post_ids),
        )
    )
    return set(rows.all())


async def _comment_like_stats(
    db: AsyncSession, comment_ids: list[str], viewer_id: str | None
) -> tuple[dict[str, int], set[str]]:
    """一次分组查询取回本页评论的点赞数，再一次 IN 查询取回「我点过赞」的评论。

    评论量按单篇帖子收敛，不做逐条 COUNT，避免详情页 N+1。
    """
    if not comment_ids:
        return {}, set()
    rows = await db.execute(
        select(CommunityCommentLike.comment_id, func.count())
        .where(CommunityCommentLike.comment_id.in_(comment_ids))
        .group_by(CommunityCommentLike.comment_id)
    )
    counts = {comment_id: int(total) for comment_id, total in rows.all()}
    liked: set[str] = set()
    if viewer_id:
        liked = set(
            (
                await db.scalars(
                    select(CommunityCommentLike.comment_id).where(
                        CommunityCommentLike.user_id == viewer_id,
                        CommunityCommentLike.comment_id.in_(comment_ids),
                    )
                )
            ).all()
        )
    return counts, liked


async def list_posts(
    db: AsyncSession, *, page: int, page_size: int, viewer_id: str | None = None
) -> dict:
    """公开帖子分页；返回前端约定的 `list / page / pageSize / total`。

    登录用户额外能看到**自己**的待审核（`PENDING`）与已驳回/下架（`REMOVED`）
    帖子，列表项带 `status` 与 `review`，刷新后状态不会丢失；他人内容仍然不可见。
    """
    if viewer_id:
        conditions = [
            or_(
                CommunityPost.status == STATUS_PUBLISHED,
                and_(
                    CommunityPost.status.in_((STATUS_PENDING, STATUS_REMOVED)),
                    CommunityPost.user_id == viewer_id,
                ),
            )
        ]
    else:
        conditions = [CommunityPost.status == STATUS_PUBLISHED]
    total = (
        await db.scalar(select(func.count()).select_from(CommunityPost).where(*conditions))
    ) or 0
    posts = (
        await db.scalars(
            select(CommunityPost)
            .where(*conditions)
            .order_by(CommunityPost.created_at.desc(), CommunityPost.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    authors = await _author_map(db, {item.user_id for item in posts})
    liked_ids = await _liked_post_ids(db, viewer_id, [item.id for item in posts])
    reviews = await latest_reviews(
        db, content_type="POST", content_ids=[item.id for item in posts]
    )
    items = [
        _post_payload(
            item,
            authors.get(item.user_id, _author_payload(None, None)),
            review=review_payload(reviews.get(item.id)),
            liked_by_me=item.id in liked_ids,
        )
        for item in posts
    ]
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": total,
    }


async def get_post_detail(
    db: AsyncSession, post_id: str, *, viewer_id: str | None = None
) -> dict:
    conditions = [CommunityPost.id == post_id]
    if viewer_id:
        conditions.append(
            or_(
                CommunityPost.status == STATUS_PUBLISHED,
                and_(
                    CommunityPost.status.in_((STATUS_PENDING, STATUS_REMOVED)),
                    CommunityPost.user_id == viewer_id,
                ),
            )
        )
    else:
        conditions.append(CommunityPost.status == STATUS_PUBLISHED)
    post = await db.scalar(select(CommunityPost).where(*conditions))
    if post is None:
        raise ApiError(80001)

    comment_conditions = [CommunityComment.post_id == post.id]
    if viewer_id:
        # 作者本人能看到自己的待审 / 已处置评论，其他人只看到已发布评论
        comment_conditions.append(
            or_(
                CommunityComment.status == STATUS_PUBLISHED,
                and_(
                    CommunityComment.status.in_((STATUS_PENDING, STATUS_REMOVED)),
                    CommunityComment.user_id == viewer_id,
                ),
            )
        )
    else:
        comment_conditions.append(CommunityComment.status == STATUS_PUBLISHED)

    comments = (
        await db.scalars(
            select(CommunityComment)
            .where(*comment_conditions)
            .order_by(CommunityComment.created_at.asc(), CommunityComment.id)
        )
    ).all()
    authors = await _author_map(
        db, {post.user_id} | {item.user_id for item in comments}
    )
    reviews = await latest_reviews(
        db, content_type="COMMENT", content_ids=[item.id for item in comments]
    )
    like_counts, liked_comment_ids = await _comment_like_stats(
        db, [item.id for item in comments], viewer_id
    )
    replies = [
        {
            "id": item.id,
            "author": authors.get(item.user_id, _author_payload(None, None)),
            "createdAt": _display_time(item.created_at),
            "content": item.body,
            "status": item.status,
            "review": review_payload(reviews.get(item.id)),
            "likes": like_counts.get(item.id, 0),
            "likedByMe": item.id in liked_comment_ids,
        }
        for item in comments
    ]
    post_reviews = await latest_reviews(
        db, content_type="POST", content_ids=[post.id]
    )
    liked_by_me = False
    if viewer_id:
        liked_by_me = (
            await db.scalar(
                select(CommunityPostLike.id).where(
                    CommunityPostLike.post_id == post.id,
                    CommunityPostLike.user_id == viewer_id,
                )
            )
        ) is not None
    return _post_payload(
        post,
        authors.get(post.user_id, _author_payload(None, None)),
        include_body=True,
        replies=replies,
        review=review_payload(post_reviews.get(post.id)),
        liked_by_me=liked_by_me,
    )


async def create_post(db: AsyncSession, user: User, payload) -> dict:
    text = f"{payload.title}\n{payload.body}"
    # 先分配内容 ID：block 时内容不落库，审核记录仍可用该 ID 对应申诉
    post_id = str(uuid.uuid4())
    outcome = await moderation_service.moderate_text(
        db,
        user,
        content=text,
        content_type="POST",
        content_id=post_id,
    )
    if outcome.decision == "block":
        raise ApiError(80003, f"内容审核未通过：{outcome.reason_text}")

    status = STATUS_PENDING if outcome.decision == "flag" else STATUS_PUBLISHED
    post = CommunityPost(
        id=post_id,
        user_id=user.id,
        title=payload.title,
        body=payload.body,
        tags=payload.tags,
        status=status,
        reply_count=0,
        like_count=0,
    )
    db.add(post)
    await db.commit()
    await db.refresh(post)

    author = (await _author_map(db, {user.id})).get(user.id, _author_payload(user, None))
    return {
        "post": _post_payload(post, author, include_body=True, replies=[]),
        "moderation": moderation_service.moderation_payload(outcome),
    }


async def create_comment(db: AsyncSession, user: User, post_id: str, payload) -> dict:
    post = await db.scalar(select(CommunityPost).where(CommunityPost.id == post_id))
    if post is None:
        raise ApiError(80001)
    if post.status != STATUS_PUBLISHED:
        raise ApiError(80006, "帖子当前不可评论")

    comment_id = str(uuid.uuid4())
    outcome = await moderation_service.moderate_text(
        db,
        user,
        content=payload.body,
        content_type="COMMENT",
        content_id=comment_id,
    )
    if outcome.decision == "block":
        raise ApiError(80003, f"内容审核未通过：{outcome.reason_text}")

    status = STATUS_PENDING if outcome.decision == "flag" else STATUS_PUBLISHED
    comment = CommunityComment(
        id=comment_id,
        post_id=post.id,
        user_id=user.id,
        body=payload.body,
        status=status,
    )
    db.add(comment)
    if status == STATUS_PUBLISHED:
        post.reply_count += 1
    await db.commit()
    await db.refresh(comment)

    author = (await _author_map(db, {user.id})).get(user.id, _author_payload(user, None))
    return {
        "comment": {
            "id": comment.id,
            "postId": comment.post_id,
            "author": author,
            "createdAt": _display_time(comment.created_at),
            "content": comment.body,
            "status": comment.status,
            "review": None,
            # 新评论还没有人点赞；保留字段让前端模型统一
            "likes": 0,
            "likedByMe": False,
        },
        "moderation": moderation_service.moderation_payload(outcome),
    }


async def _like_payload(db: AsyncSession, post_id: str, user_id: str) -> dict:
    """点赞后的权威状态：以数据库为准，避免返回内存中的旧计数。"""
    likes = await db.scalar(
        select(CommunityPost.like_count).where(CommunityPost.id == post_id)
    )
    if likes is None:
        raise ApiError(80001)
    liked = (
        await db.scalar(
            select(CommunityPostLike.id).where(
                CommunityPostLike.post_id == post_id,
                CommunityPostLike.user_id == user_id,
            )
        )
    ) is not None
    return {"postId": post_id, "liked": liked, "likes": int(likes)}


async def set_post_like(
    db: AsyncSession, user: User, post_id: str, *, liked: bool
) -> dict:
    """点赞 / 取消点赞：幂等，重复调用不重复计数。

    - 仅 `PUBLISHED` 帖子可点赞；待审 / 已下架的帖子返回 `80006`；
    - 点赞先写关系行，唯一约束 `(post_id, user_id)` 兜底并发重复；只有真正
      插入成功才 `like_count + 1`，因此并发重复点赞不会把计数加多；
    - 取消点赞按删除影响行数决定是否 `like_count - 1`，重复取消不会减成负数；
    - 返回以数据库为准的 `{postId, liked, likes}`。
    """
    post = await db.scalar(select(CommunityPost).where(CommunityPost.id == post_id))
    if post is None:
        raise ApiError(80001)
    if post.status != STATUS_PUBLISHED:
        raise ApiError(80006, "帖子当前不可点赞")

    if liked:
        exists = await db.scalar(
            select(CommunityPostLike.id).where(
                CommunityPostLike.post_id == post.id,
                CommunityPostLike.user_id == user.id,
            )
        )
        if exists is None:
            db.add(CommunityPostLike(post_id=post.id, user_id=user.id))
            try:
                await db.flush()
            except IntegrityError:
                # 并发重复点赞：唯一约束拦住第二条插入，回滚后按「已点赞」返回
                await db.rollback()
                return await _like_payload(db, post_id, user.id)
            await db.execute(
                update(CommunityPost)
                .where(CommunityPost.id == post.id)
                .values(like_count=CommunityPost.like_count + 1)
            )
        await db.commit()
    else:
        result = await db.execute(
            delete(CommunityPostLike).where(
                CommunityPostLike.post_id == post.id,
                CommunityPostLike.user_id == user.id,
            )
        )
        if (result.rowcount or 0) > 0:
            await db.execute(
                update(CommunityPost)
                .where(
                    CommunityPost.id == post.id,
                    CommunityPost.like_count > 0,
                )
                .values(like_count=CommunityPost.like_count - 1)
            )
        await db.commit()

    return await _like_payload(db, post_id, user.id)


async def _comment_like_payload(
    db: AsyncSession, comment_id: str, user_id: str
) -> dict:
    """评论点赞后的权威状态：实时聚合，不依赖可能过期的内存值。"""
    likes = await db.scalar(
        select(func.count())
        .select_from(CommunityCommentLike)
        .where(CommunityCommentLike.comment_id == comment_id)
    )
    liked = (
        await db.scalar(
            select(CommunityCommentLike.id).where(
                CommunityCommentLike.comment_id == comment_id,
                CommunityCommentLike.user_id == user_id,
            )
        )
    ) is not None
    return {"commentId": comment_id, "liked": liked, "likes": int(likes or 0)}


async def set_comment_like(
    db: AsyncSession, user: User, comment_id: str, *, liked: bool
) -> dict:
    """评论点赞 / 取消点赞：幂等。

    - 评论不存在返回 `80002`；评论或所属帖子非 `PUBLISHED` 返回 `80006`；
    - 点赞先写关系行，`(comment_id, user_id)` 唯一约束兜底并发重复；
    - 取消点赞按删除影响行数处理，重复取消不会改变状态；
    - 返回以数据库为准的 `{commentId, liked, likes}`。
    """
    row = (
        await db.execute(
            select(CommunityComment, CommunityPost.status)
            .join(CommunityPost, CommunityPost.id == CommunityComment.post_id)
            .where(CommunityComment.id == comment_id)
        )
    ).first()
    if row is None:
        raise ApiError(80002)
    comment, post_status = row
    if comment.status != STATUS_PUBLISHED or post_status != STATUS_PUBLISHED:
        raise ApiError(80006, "评论当前不可点赞")

    if liked:
        exists = await db.scalar(
            select(CommunityCommentLike.id).where(
                CommunityCommentLike.comment_id == comment.id,
                CommunityCommentLike.user_id == user.id,
            )
        )
        if exists is None:
            db.add(
                CommunityCommentLike(comment_id=comment.id, user_id=user.id)
            )
            try:
                await db.flush()
            except IntegrityError:
                # 并发重复点赞：唯一约束拦住第二条插入，回滚后按「已点赞」返回
                await db.rollback()
                return await _comment_like_payload(db, comment_id, user.id)
        await db.commit()
    else:
        await db.execute(
            delete(CommunityCommentLike).where(
                CommunityCommentLike.comment_id == comment.id,
                CommunityCommentLike.user_id == user.id,
            )
        )
        await db.commit()

    return await _comment_like_payload(db, comment_id, user.id)


__all__ = [
    "STATUS_PENDING",
    "STATUS_PUBLISHED",
    "STATUS_REMOVED",
    "create_comment",
    "create_post",
    "get_post_detail",
    "list_posts",
    "set_comment_like",
    "set_post_like",
]
