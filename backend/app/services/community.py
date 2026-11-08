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

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models import CommunityComment, CommunityPost, StudentProfile, User
from app.services import moderation as moderation_service
from app.services.moderation import latest_reviews, review_payload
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
        "school": (profile.school if profile else "") or "",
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
) -> dict:
    payload = {
        "id": post.id,
        "title": post.title,
        "author": author,
        "tags": list(post.tags or []),
        "createdAt": _display_time(post.created_at),
        "repliesCount": post.reply_count,
        "likes": post.like_count,
        "summary": _summary(post.body),
        "status": post.status,
        "review": review,
    }
    if include_body:
        payload["body"] = post.body
    if replies is not None:
        payload["replies"] = replies
    return payload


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
    reviews = await latest_reviews(
        db, content_type="POST", content_ids=[item.id for item in posts]
    )
    items = [
        _post_payload(
            item,
            authors.get(item.user_id, _author_payload(None, None)),
            review=review_payload(reviews.get(item.id)),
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
    replies = [
        {
            "id": item.id,
            "author": authors.get(item.user_id, _author_payload(None, None)),
            "createdAt": _display_time(item.created_at),
            "content": item.body,
            "status": item.status,
            "review": review_payload(reviews.get(item.id)),
        }
        for item in comments
    ]
    post_reviews = await latest_reviews(
        db, content_type="POST", content_ids=[post.id]
    )
    return _post_payload(
        post,
        authors.get(post.user_id, _author_payload(None, None)),
        include_body=True,
        replies=replies,
        review=review_payload(post_reviews.get(post.id)),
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
        },
        "moderation": moderation_service.moderation_payload(outcome),
    }


__all__ = [
    "STATUS_PENDING",
    "STATUS_PUBLISHED",
    "STATUS_REMOVED",
    "create_comment",
    "create_post",
    "get_post_detail",
    "list_posts",
]
