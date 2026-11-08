"""管理端内容审核：待审队列、人工处置、原始审核记录与处置留痕查询。

权限口径：
- `SCHOOL_ADMIN` 只能查看/处置作者本校内容；账号未绑定合法学校时直接拒绝；
- `SUPER_ADMIN` 可查看全部，并可按 `school_code` 筛选；
- 跨校访问统一返回 `403 / 20008`，不暴露其它学校的内容是否存在。

状态流转：
- `APPROVE`：`PENDING -> PUBLISHED`；
- `REJECT`：`PENDING -> REMOVED`（驳回）；
- `HIDE`：`PUBLISHED -> REMOVED`（下架）；
- 已处于目标状态时按幂等处理：返回当前结果，不新增处置留痕。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError
from app.models import (
    CommunityComment,
    CommunityPost,
    ModerationAction,
    ModerationRecord,
    User,
    UserRole,
)
from app.services.community import (
    STATUS_PENDING,
    STATUS_PUBLISHED,
    STATUS_REMOVED,
)
from app.services.moderation import latest_reviews, review_payload
from app.utils.context import iso_now
from app.utils.masking import mask_student_id

CONTENT_POST = "POST"
CONTENT_COMMENT = "COMMENT"
_CONTENT_TYPES = (CONTENT_POST, CONTENT_COMMENT)

_TARGET_STATUS = {
    "APPROVE": STATUS_PUBLISHED,
    "REJECT": STATUS_REMOVED,
    "HIDE": STATUS_REMOVED,
}
# 每个动作允许从哪些状态发起；不在集合内的状态返回 80008
_ALLOWED_FROM = {
    "APPROVE": (STATUS_PENDING, STATUS_PUBLISHED),
    "REJECT": (STATUS_PENDING, STATUS_REMOVED),
    "HIDE": (STATUS_PUBLISHED, STATUS_REMOVED),
}


def _school_scope(actor: User) -> str | None:
    """返回强制学校过滤值；SUPER_ADMIN 返回 None 表示不限制。"""
    if actor.role == UserRole.SUPER_ADMIN:
        return None
    school = (actor.school_code or "").strip().upper()
    if school not in settings.school_code_set:
        raise ApiError(20008, "账号未绑定学校，无法查看审核内容")
    return school


def _school_name(code: str | None) -> str:
    if not code:
        return ""
    return settings.school_name_map.get(code.upper(), code.upper())


def _author_payload(user: User) -> dict[str, Any]:
    """管理端作者摘要：学号必须脱敏，学校同时返回代码与可读名称。"""
    return {
        "student_id": mask_student_id(user.student_id),
        "nickname": user.nickname or "",
        "school_code": user.school_code or "",
        "school_name": _school_name(user.school_code),
    }


def _moderation_payload(record: ModerationRecord | None) -> dict[str, Any] | None:
    if record is None:
        return None
    return {
        "decision": record.decision,
        "reason_code": record.reason_code,
        "reason_text": record.reason_text,
        "source": record.source,
        "model": record.model,
        "error_kind": record.error_kind,
        "created_at": iso_now(record.created_at),
    }


def _queue_item(
    content_type: str,
    row: CommunityPost | CommunityComment,
    author: User,
    record: ModerationRecord | None,
    action: ModerationAction | None,
    *,
    post_title: str | None = None,
) -> dict[str, Any]:
    item = {
        "content_type": content_type,
        "id": row.id,
        "status": row.status,
        "author": _author_payload(author),
        "moderation": _moderation_payload(record),
        "created_at": iso_now(row.created_at),
        "review": review_payload(action),
    }
    if content_type == CONTENT_POST:
        item["title"] = row.title
        item["excerpt"] = (record.excerpt if record else "") or ""
    else:
        item["post_id"] = row.post_id
        item["post_title"] = post_title or ""
        item["excerpt"] = (record.excerpt if record else "") or ""
    return item


async def _latest_records(
    db: AsyncSession, content_type: str, content_ids: list[str]
) -> dict[str, ModerationRecord]:
    if not content_ids:
        return {}
    rows = (
        await db.scalars(
            select(ModerationRecord)
            .where(
                ModerationRecord.content_type == content_type,
                ModerationRecord.content_id.in_(content_ids),
            )
            .order_by(ModerationRecord.created_at.desc(), ModerationRecord.id)
        )
    ).all()
    result: dict[str, ModerationRecord] = {}
    for row in rows:
        result.setdefault(row.content_id, row)
    return result


async def _latest_record(
    db: AsyncSession, content_type: str, content_id: str
) -> ModerationRecord | None:
    return await db.scalar(
        select(ModerationRecord)
        .where(
            ModerationRecord.content_type == content_type,
            ModerationRecord.content_id == content_id,
        )
        .order_by(ModerationRecord.created_at.desc(), ModerationRecord.id)
        .limit(1)
    )


def _reason_filter(statement: Select, content_type: str, reason_code: str | None) -> Select:
    if not reason_code:
        return statement
    exists_clause = (
        select(ModerationRecord.id)
        .where(
            ModerationRecord.content_type == content_type,
            ModerationRecord.content_id == (
                CommunityPost.id
                if content_type == CONTENT_POST
                else CommunityComment.id
            ),
            ModerationRecord.reason_code == reason_code,
        )
        .exists()
    )
    return statement.where(exists_clause)


async def _paginate(
    db: AsyncSession,
    statement: Select,
    count_statement: Select,
    *,
    page: int,
    page_size: int,
) -> tuple[list[Any], int]:
    total = int((await db.scalar(count_statement)) or 0)
    rows = (
        await db.execute(
            statement.offset((page - 1) * page_size).limit(page_size)
        )
    ).all()
    return list(rows), total


def _page_payload(items: list[dict[str, Any]], page: int, page_size: int, total: int) -> dict:
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "has_next": page * page_size < total,
    }


async def list_posts_for_review(
    db: AsyncSession,
    *,
    actor: User,
    status: str,
    reason_code: str | None,
    school_code: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    forced_school = _school_scope(actor)
    conditions = [CommunityPost.status == status]
    if forced_school:
        conditions.append(User.school_code == forced_school)
    elif school_code:
        conditions.append(User.school_code == school_code.strip().upper())

    join_condition = CommunityPost.user_id == User.id
    statement: Select = select(CommunityPost, User).join(User, join_condition)
    count_statement: Select = (
        select(func.count())
        .select_from(CommunityPost)
        .join(User, join_condition)
    )
    statement = _reason_filter(statement, CONTENT_POST, reason_code)
    count_statement = _reason_filter(count_statement, CONTENT_POST, reason_code)
    statement = statement.where(*conditions).order_by(
        CommunityPost.created_at.asc(), CommunityPost.id
    )
    count_statement = count_statement.where(*conditions)

    rows, total = await _paginate(
        db, statement, count_statement, page=page, page_size=page_size
    )
    post_ids = [row[0].id for row in rows]
    records = await _latest_records(db, CONTENT_POST, post_ids)
    reviews = await latest_reviews(db, content_type=CONTENT_POST, content_ids=post_ids)
    items = [
        _queue_item(CONTENT_POST, post, author, records.get(post.id), reviews.get(post.id))
        for post, author in rows
    ]
    return _page_payload(items, page, page_size, total)


async def list_comments_for_review(
    db: AsyncSession,
    *,
    actor: User,
    status: str,
    reason_code: str | None,
    school_code: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    forced_school = _school_scope(actor)
    conditions = [CommunityComment.status == status]
    if forced_school:
        conditions.append(User.school_code == forced_school)
    elif school_code:
        conditions.append(User.school_code == school_code.strip().upper())

    join_user = CommunityComment.user_id == User.id
    join_post = CommunityPost.id == CommunityComment.post_id
    statement: Select = (
        select(CommunityComment, User, CommunityPost.title)
        .join(User, join_user)
        .join(CommunityPost, join_post)
    )
    count_statement: Select = (
        select(func.count())
        .select_from(CommunityComment)
        .join(User, join_user)
    )
    statement = _reason_filter(statement, CONTENT_COMMENT, reason_code)
    count_statement = _reason_filter(count_statement, CONTENT_COMMENT, reason_code)
    statement = statement.where(*conditions).order_by(
        CommunityComment.created_at.asc(), CommunityComment.id
    )
    count_statement = count_statement.where(*conditions)

    rows, total = await _paginate(
        db, statement, count_statement, page=page, page_size=page_size
    )
    comment_ids = [row[0].id for row in rows]
    records = await _latest_records(db, CONTENT_COMMENT, comment_ids)
    reviews = await latest_reviews(db, content_type=CONTENT_COMMENT, content_ids=comment_ids)
    items = [
        _queue_item(
            CONTENT_COMMENT,
            comment,
            author,
            records.get(comment.id),
            reviews.get(comment.id),
            post_title=title,
        )
        for comment, author, title in rows
    ]
    return _page_payload(items, page, page_size, total)


async def _load_content(
    db: AsyncSession, content_type: str, content_id: str
) -> tuple[Any, User, str | None]:
    if content_type == CONTENT_POST:
        row = (
            await db.execute(
                select(CommunityPost, User)
                .join(User, CommunityPost.user_id == User.id)
                .where(CommunityPost.id == content_id)
            )
        ).first()
        if row is None:
            raise ApiError(80001)
        return row[0], row[1], None

    row = (
        await db.execute(
            select(CommunityComment, User, CommunityPost.title)
            .join(User, CommunityComment.user_id == User.id)
            .join(CommunityPost, CommunityPost.id == CommunityComment.post_id)
            .where(CommunityComment.id == content_id)
        )
    ).first()
    if row is None:
        raise ApiError(80002)
    return row[0], row[1], row[2]


def _check_school(actor: User, author: User) -> None:
    forced_school = _school_scope(actor)
    if forced_school and (author.school_code or "").strip().upper() != forced_school:
        # 跨校越权统一按权限不足处理，不泄漏内容是否存在
        raise ApiError(20008, "无权处置其他学校的内容")


async def review_content(
    db: AsyncSession,
    *,
    actor: User,
    content_type: str,
    content_id: str,
    action: str,
    reason: str | None,
    source_ip: str | None,
) -> dict[str, Any]:
    if content_type not in _CONTENT_TYPES:
        raise ApiError(10001, "内容类型非法")

    content, author, post_title = await _load_content(db, content_type, content_id)
    _check_school(actor, author)

    allowed_from = _ALLOWED_FROM[action]
    target_status = _TARGET_STATUS[action]
    if content.status not in allowed_from:
        raise ApiError(80008, "内容当前状态不允许该处置")

    record = await _latest_record(db, content_type, content_id)
    # 已处于目标状态：幂等返回当前结果，不重复写处置留痕
    if content.status == target_status:
        reviews = await latest_reviews(
            db, content_type=content_type, content_ids=[content_id]
        )
        return _queue_item(
            content_type, content, author, record, reviews.get(content_id),
            post_title=post_title,
        )

    old_status = content.status
    content.status = target_status

    if content_type == CONTENT_COMMENT:
        post = await db.scalar(
            select(CommunityPost).where(CommunityPost.id == content.post_id)
        )
        if post is not None:
            if action == "APPROVE":
                post.reply_count += 1
            elif action == "HIDE":
                post.reply_count = max(post.reply_count - 1, 0)

    moderation_action = ModerationAction(
        content_type=content_type,
        content_id=content_id,
        actor_id=actor.id,
        author_id=author.id,
        school_code=author.school_code,
        action=action,
        old_status=old_status,
        new_status=target_status,
        reason=(reason or "").strip(),
        source_ip=source_ip,
    )
    db.add(moderation_action)
    await db.commit()
    await db.refresh(content)
    await db.refresh(moderation_action)
    return _queue_item(
        content_type, content, author, record, moderation_action,
        post_title=post_title,
    )


async def list_records(
    db: AsyncSession,
    *,
    actor: User,
    content_type: str | None,
    content_id: str | None,
    decision: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    forced_school = _school_scope(actor)
    conditions = []
    if content_type:
        conditions.append(ModerationRecord.content_type == content_type)
    if content_id:
        conditions.append(ModerationRecord.content_id == content_id)
    if decision:
        conditions.append(ModerationRecord.decision == decision)
    if forced_school:
        conditions.append(User.school_code == forced_school)

    statement: Select = (
        select(ModerationRecord, User)
        .join(User, ModerationRecord.user_id == User.id)
        .where(*conditions)
        .order_by(ModerationRecord.created_at.desc(), ModerationRecord.id)
    )
    count_statement: Select = (
        select(func.count())
        .select_from(ModerationRecord)
        .join(User, ModerationRecord.user_id == User.id)
        .where(*conditions)
    )
    rows, total = await _paginate(
        db, statement, count_statement, page=page, page_size=page_size
    )
    items = [
        {
            "id": record.id,
            "content_type": record.content_type,
            "content_id": record.content_id,
            "decision": record.decision,
            "reason_code": record.reason_code,
            "reason_text": record.reason_text,
            "source": record.source,
            "model": record.model,
            "error_kind": record.error_kind,
            "latency_ms": record.latency_ms,
            "excerpt": record.excerpt,
            "content_hash": record.content_hash,
            "author": _author_payload(author),
            "created_at": iso_now(record.created_at),
        }
        for record, author in rows
    ]
    return _page_payload(items, page, page_size, total)


async def list_actions(
    db: AsyncSession,
    *,
    actor: User,
    content_type: str | None,
    content_id: str | None,
    action: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    forced_school = _school_scope(actor)
    conditions = []
    if content_type:
        conditions.append(ModerationAction.content_type == content_type)
    if content_id:
        conditions.append(ModerationAction.content_id == content_id)
    if action:
        conditions.append(ModerationAction.action == action)
    if forced_school:
        conditions.append(ModerationAction.school_code == forced_school)

    statement: Select = select(ModerationAction).where(*conditions).order_by(
        ModerationAction.created_at.desc(), ModerationAction.id
    )
    count_statement: Select = (
        select(func.count()).select_from(ModerationAction).where(*conditions)
    )
    rows, total = await _paginate(
        db, statement, count_statement, page=page, page_size=page_size
    )
    actions = [row[0] for row in rows]
    user_ids = {item.actor_id for item in actions if item.actor_id}
    user_ids |= {item.author_id for item in actions if item.author_id}
    users = {
        item.id: item
        for item in (await db.scalars(select(User).where(User.id.in_(user_ids)))).all()
    }
    items = []
    for item in actions:
        actor_user = users.get(item.actor_id or "")
        author_user = users.get(item.author_id or "")
        items.append(
            {
                "id": item.id,
                "content_type": item.content_type,
                "content_id": item.content_id,
                "action": item.action,
                "old_status": item.old_status,
                "new_status": item.new_status,
                "reason": item.reason,
                "school_code": item.school_code,
                "actor": _author_payload(actor_user) if actor_user else None,
                "author": _author_payload(author_user) if author_user else None,
                "created_at": iso_now(item.created_at),
            }
        )
    return _page_payload(items, page, page_size, total)


__all__ = [
    "CONTENT_COMMENT",
    "CONTENT_POST",
    "list_actions",
    "list_comments_for_review",
    "list_posts_for_review",
    "list_records",
    "review_content",
]
