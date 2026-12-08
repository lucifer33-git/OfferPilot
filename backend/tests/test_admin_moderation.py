"""管理端人工审核：队列、处置、权限、作者可见性与留痕。

覆盖口径：
- 帖子/评论待审队列返回命中原因、脱敏摘要与作者手机号（脱敏）；
- 管理员可查看并处置全部内容，普通用户统一 403/20008；
- APPROVE/REJECT/HIDE 状态流转、幂等、理由必填；
- 作者本人能看到自己 PENDING/REMOVED 内容与处置理由，其他人看不到；
- 审核原始记录与处置留痕可按内容筛选查询。
"""

from __future__ import annotations

from sqlalchemy import func, select

from app.models import (
    CommunityComment,
    CommunityPost,
    ModerationAction,
    User,
    UserRole,
)
from tests.helpers import API

POSTS = f"{API}/community/posts"
ADMIN_POSTS = f"{API}/admin/moderation/posts"
ADMIN_COMMENTS = f"{API}/admin/moderation/comments"
ADMIN_RECORDS = f"{API}/admin/moderation/records"
ADMIN_ACTIONS = f"{API}/admin/moderation/actions"


async def _set_account(
    session_factory,
    user_id: str,
    *,
    role: str | None = None,
) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == user_id))
        if role is not None:
            user.role = role
        await session.commit()


async def _register(client, user_factory, phone: str, nickname: str) -> dict:
    account = await user_factory(phone=phone, nickname=nickname)
    assert account["user"]["nickname"] == nickname
    return account


async def _flag_post(client, headers, title: str = "找学习搭子") -> dict:
    """命中 RULE_PII，进入 PENDING。"""
    response = await client.post(
        POSTS,
        json={
            "title": title,
            "body": "可以加微信 13812345678 一起刷题，有空私聊。",
            "tags": [],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["post"]


async def _published_post(client, headers, title: str = "正常技术分享") -> dict:
    response = await client.post(
        POSTS,
        json={
            "title": title,
            "body": "记录一次数据库索引优化的排查过程，供参考。",
            "tags": [],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["post"]["status"] == "PUBLISHED"
    return response.json()["data"]["post"]


async def _flag_comment(client, headers, post_id: str) -> dict:
    response = await client.post(
        f"{POSTS}/{post_id}/comments",
        json={"content": "加微信 13812345678，一起准备面试。"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["comment"]["status"] == "PENDING"
    return response.json()["data"]["comment"]


async def test_super_admin_queue_returns_reason_and_masked_author(
    client, user_factory, session_factory
):
    author = await _register(client, user_factory, "13900000401", "示例高校作者")
    await _set_account(
        session_factory, author["id"]
    )
    post = await _flag_post(client, author["headers"])

    # 评论挂在一条正常帖子上，避免受帖子状态影响
    other = await _register(client, user_factory, "13900000402", "评论作者")
    await _set_account(session_factory, other["id"])
    published = await _published_post(client, other["headers"])
    comment = await _flag_comment(client, other["headers"], published["id"])

    super_admin = await _register(client, user_factory, "13900000403", "超管")
    await _set_account(session_factory, super_admin["id"], role=UserRole.SUPER_ADMIN)

    posts = await client.get(ADMIN_POSTS, headers=super_admin["headers"])
    assert posts.status_code == 200, posts.text
    items = posts.json()["data"]["items"]
    assert len(items) == 1
    item = items[0]
    assert item["id"] == post["id"]
    assert item["content_type"] == "POST"
    assert item["status"] == "PENDING"
    assert item["moderation"]["reason_code"] == "RULE_PII"
    assert item["author"]["phone"]
    assert "*" in item["author"]["phone"]
    assert "13812345678" not in item["excerpt"]
    assert item["review"] is None

    comments = await client.get(ADMIN_COMMENTS, headers=super_admin["headers"])
    assert comments.status_code == 200, comments.text
    comment_items = comments.json()["data"]["items"]
    assert len(comment_items) == 1
    c_item = comment_items[0]
    assert c_item["id"] == comment["id"]
    assert c_item["content_type"] == "COMMENT"
    assert c_item["post_id"] == published["id"]
    assert c_item["post_title"] == published["title"]
    assert c_item["moderation"]["reason_code"] == "RULE_PII"
    assert "13812345678" not in c_item["excerpt"]

    # 原因码过滤
    assert (
        await client.get(
            ADMIN_POSTS, params={"reason_code": "RULE_PII"}, headers=super_admin["headers"]
        )
    ).json()["data"]["total"] == 1
    assert (
        await client.get(
            ADMIN_POSTS, params={"reason_code": "AD"}, headers=super_admin["headers"]
        )
    ).json()["data"]["total"] == 0


async def test_admin_can_review_all_content_and_normal_user_forbidden(
    client, user_factory, session_factory
):
    author = await _register(client, user_factory, "13900000410", "待审作者")
    post = await _flag_post(client, author["headers"], "待审帖子")

    admin = await _register(client, user_factory, "13900000412", "管理员")
    await _set_account(
        session_factory, admin["id"], role=UserRole.SCHOOL_ADMIN
    )

    listing = await client.get(ADMIN_POSTS, headers=admin["headers"])
    assert listing.status_code == 200, listing.text
    body = listing.json()["data"]
    assert body["total"] == 1
    assert body["items"][0]["id"] == post["id"]

    approved = await client.patch(
        f"{ADMIN_POSTS}/{post['id']}",
        json={"action": "APPROVE"},
        headers=admin["headers"],
    )
    assert approved.status_code == 200, approved.text

    # 普通用户全部拒绝
    normal = await _register(client, user_factory, "13900000415", "普通用户")
    for url in (ADMIN_POSTS, ADMIN_COMMENTS, ADMIN_RECORDS, ADMIN_ACTIONS):
        response = await client.get(url, headers=normal["headers"])
        assert response.status_code == 403, response.text
        assert response.json()["code"] == 20008
    patch_response = await client.patch(
        f"{ADMIN_POSTS}/{post['id']}",
        json={"action": "APPROVE"},
        headers=normal["headers"],
    )
    assert patch_response.status_code == 403


async def test_approve_is_idempotent_and_publishes_for_everyone(
    client, user_factory, session_factory
):
    author = await _register(client, user_factory, "13900000420", "待审作者")
    await _set_account(session_factory, author["id"])
    post = await _flag_post(client, author["headers"])

    admin = await _register(client, user_factory, "13900000421", "审核员")
    await _set_account(session_factory, admin["id"], role=UserRole.SUPER_ADMIN)

    approved = await client.patch(
        f"{ADMIN_POSTS}/{post['id']}", json={"action": "APPROVE"}, headers=admin["headers"]
    )
    assert approved.status_code == 200, approved.text
    data = approved.json()["data"]
    assert data["status"] == "PUBLISHED"
    assert data["review"]["action"] == "APPROVE"

    # 作者本人与其他用户均可见
    author_list = await client.get(POSTS, headers=author["headers"])
    assert author_list.json()["data"]["total"] == 1
    assert author_list.json()["data"]["list"][0]["status"] == "PUBLISHED"
    guest_list = await client.get(POSTS)
    assert guest_list.json()["data"]["total"] == 1

    # 重复通过：幂等 200，不新增处置留痕
    again = await client.patch(
        f"{ADMIN_POSTS}/{post['id']}", json={"action": "APPROVE"}, headers=admin["headers"]
    )
    assert again.status_code == 200
    assert again.json()["data"]["status"] == "PUBLISHED"
    actions = await client.get(
        ADMIN_ACTIONS, params={"content_id": post["id"]}, headers=admin["headers"]
    )
    assert actions.json()["data"]["total"] == 1

    async with session_factory() as session:
        action_rows = (
            await session.scalar(
                select(func.count())
                .select_from(ModerationAction)
                .where(ModerationAction.content_id == post["id"])
            )
        ) or 0
    assert action_rows == 1


async def test_reject_and_hide_keep_author_feedback(
    client, user_factory, session_factory
):
    author = await _register(client, user_factory, "13900000430", "被驳回作者")
    await _set_account(session_factory, author["id"])

    pending = await _flag_post(client, author["headers"], "待驳回帖子")
    admin = await _register(client, user_factory, "13900000431", "审核员")
    await _set_account(session_factory, admin["id"], role=UserRole.SUPER_ADMIN)

    # 驳回必须填写理由
    missing_reason = await client.patch(
        f"{ADMIN_POSTS}/{pending['id']}", json={"action": "REJECT"}, headers=admin["headers"]
    )
    assert missing_reason.status_code == 422
    assert missing_reason.json()["code"] == 10001

    rejected = await client.patch(
        f"{ADMIN_POSTS}/{pending['id']}",
        json={"action": "REJECT", "reason": "请勿在帖子中留联系方式，可改用私信"},
        headers=admin["headers"],
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["data"]["status"] == "REMOVED"

    # 作者仍能看到帖子与理由，其他用户不可见
    own_list = await client.get(POSTS, headers=author["headers"])
    assert own_list.json()["data"]["total"] == 1
    own_item = own_list.json()["data"]["list"][0]
    assert own_item["status"] == "REMOVED"
    assert own_item["review"]["action"] == "REJECT"
    assert "联系方式" in own_item["review"]["reason"]

    own_detail = await client.get(f"{POSTS}/{pending['id']}", headers=author["headers"])
    assert own_detail.status_code == 200
    assert own_detail.json()["data"]["review"]["reason"] == own_item["review"]["reason"]

    guest_list = await client.get(POSTS)
    assert guest_list.json()["data"]["total"] == 0
    guest_detail = await client.get(f"{POSTS}/{pending['id']}")
    assert guest_detail.status_code == 404

    # 移除已发布帖子：已发布 → 下架；状态冲突返回 80008
    published = await _published_post(client, author["headers"], "待下架帖子")
    conflict_reject = await client.patch(
        f"{ADMIN_POSTS}/{published['id']}",
        json={"action": "REJECT", "reason": "应走下架流程"},
        headers=admin["headers"],
    )
    assert conflict_reject.status_code == 409
    assert conflict_reject.json()["code"] == 80008

    hidden = await client.patch(
        f"{ADMIN_POSTS}/{published['id']}",
        json={"action": "HIDE", "reason": "内容不符合社区规范"},
        headers=admin["headers"],
    )
    assert hidden.status_code == 200, hidden.text
    assert hidden.json()["data"]["status"] == "REMOVED"
    assert (await client.get(POSTS)).json()["data"]["total"] == 0

    # 待审帖子不能直接下架，只能用驳回
    pending2 = await _flag_post(client, author["headers"], "待审帖子2")
    conflict_hide = await client.patch(
        f"{ADMIN_POSTS}/{pending2['id']}",
        json={"action": "HIDE", "reason": "状态不匹配"},
        headers=admin["headers"],
    )
    assert conflict_hide.status_code == 409
    assert conflict_hide.json()["code"] == 80008


async def test_comment_visibility_and_reply_count(client, user_factory, session_factory):
    author = await _register(client, user_factory, "13900000440", "评论作者")
    await _set_account(session_factory, author["id"])
    post = await _published_post(client, author["headers"])
    comment = await _flag_comment(client, author["headers"], post["id"])

    admin = await _register(client, user_factory, "13900000441", "审核员")
    await _set_account(session_factory, admin["id"], role=UserRole.SUPER_ADMIN)

    # 作者本人能看到待审评论，游客看不到
    own_detail = await client.get(f"{POSTS}/{post['id']}", headers=author["headers"])
    replies = own_detail.json()["data"]["replies"]
    assert len(replies) == 1
    assert replies[0]["status"] == "PENDING"
    assert replies[0]["review"] is None
    assert own_detail.json()["data"]["repliesCount"] == 0

    guest_detail = await client.get(f"{POSTS}/{post['id']}")
    assert guest_detail.json()["data"]["replies"] == []
    assert guest_detail.json()["data"]["repliesCount"] == 0

    # 通过评论后，所有人可见且回复数 +1
    approved = await client.patch(
        f"{ADMIN_COMMENTS}/{comment['id']}", json={"action": "APPROVE"}, headers=admin["headers"]
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["data"]["status"] == "PUBLISHED"
    guest_again = await client.get(f"{POSTS}/{post['id']}")
    assert guest_again.json()["data"]["repliesCount"] == 1
    assert guest_again.json()["data"]["replies"][0]["id"] == comment["id"]

    # 下架已发布评论：回复数回落，作者能看到处置理由
    hidden = await client.patch(
        f"{ADMIN_COMMENTS}/{comment['id']}",
        json={"action": "HIDE", "reason": "评论包含不当内容"},
        headers=admin["headers"],
    )
    assert hidden.status_code == 200, hidden.text
    assert (await client.get(f"{POSTS}/{post['id']}")).json()["data"]["repliesCount"] == 0

    own_after = await client.get(f"{POSTS}/{post['id']}", headers=author["headers"])
    reply_after = own_after.json()["data"]["replies"][0]
    assert reply_after["status"] == "REMOVED"
    assert reply_after["review"]["action"] == "HIDE"
    assert reply_after["review"]["reason"] == "评论包含不当内容"

    async with session_factory() as session:
        stored = await session.scalar(
            select(CommunityComment).where(CommunityComment.id == comment["id"])
        )
        assert stored.status == "REMOVED"


async def test_records_and_actions_are_visible_to_admin(client, user_factory, session_factory):
    first_author = await _register(client, user_factory, "13900000450", "作者甲")
    first_post = await _flag_post(client, first_author["headers"], "记录一")

    second_author = await _register(client, user_factory, "13900000451", "作者乙")
    await _flag_post(client, second_author["headers"], "记录二")

    admin = await _register(client, user_factory, "13900000452", "管理员")
    await _set_account(
        session_factory, admin["id"], role=UserRole.SCHOOL_ADMIN
    )
    await client.patch(
        f"{ADMIN_POSTS}/{first_post['id']}",
        json={"action": "APPROVE"},
        headers=admin["headers"],
    )

    records = await client.get(ADMIN_RECORDS, headers=admin["headers"])
    assert records.status_code == 200, records.text
    body = records.json()["data"]
    assert body["total"] == 2
    assert body["items"][0]["reason_code"] == "RULE_PII"
    assert "*" in body["items"][0]["author"]["phone"]

    actions = await client.get(ADMIN_ACTIONS, headers=admin["headers"])
    assert actions.status_code == 200, actions.text
    action_body = actions.json()["data"]
    assert action_body["total"] == 1
    assert action_body["items"][0]["action"] == "APPROVE"
    assert action_body["items"][0]["actor"]["nickname"] == "管理员"

    super_admin = await _register(client, user_factory, "13900000453", "超管")
    await _set_account(session_factory, super_admin["id"], role=UserRole.SUPER_ADMIN)
    assert (
        await client.get(ADMIN_RECORDS, headers=super_admin["headers"])
    ).json()["data"]["total"] == 2
    assert (
        await client.get(
            ADMIN_RECORDS,
            params={"content_type": "COMMENT"},
            headers=super_admin["headers"],
        )
    ).json()["data"]["total"] == 0

    async with session_factory() as session:
        total_posts = (
            await session.scalar(select(func.count()).select_from(CommunityPost))
        ) or 0
        total_actions = (
            await session.scalar(select(func.count()).select_from(ModerationAction))
        ) or 0
    assert total_posts == 2
    assert total_actions == 1
