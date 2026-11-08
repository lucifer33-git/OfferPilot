"""社区点赞：幂等、计数一致、可见性与权限边界（全离线）。"""

from __future__ import annotations

from sqlalchemy import func, select

from app.models import CommunityPost, CommunityPostLike

API = "/api/v1"
POSTS = f"{API}/community/posts"


async def _create_post(client, headers, *, title: str = "点赞测试帖", body: str | None = None):
    response = await client.post(
        POSTS,
        json={
            "title": title,
            "body": body or "记录一次秋招复盘，重点是项目复盘与技能补齐计划。",
            "tags": ["测试"],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["post"]


async def _like(client, post_id: str, headers):
    return await client.put(f"{POSTS}/{post_id}/like", headers=headers)


async def _unlike(client, post_id: str, headers):
    return await client.delete(f"{POSTS}/{post_id}/like", headers=headers)


async def test_like_is_idempotent_and_visible_to_liker(
    client, user_factory, session_factory
):
    author = await user_factory(phone="13900000201", nickname="作者")
    liker = await user_factory(phone="13900000202", nickname="点赞者")
    post = await _create_post(client, author["headers"])

    first = await _like(client, post["id"], liker["headers"])
    assert first.status_code == 200, first.text
    assert first.json()["data"] == {"postId": post["id"], "liked": True, "likes": 1}

    # 重复点赞：不报错、不重复计数
    second = await _like(client, post["id"], liker["headers"])
    assert second.status_code == 200, second.text
    assert second.json()["data"]["liked"] is True
    assert second.json()["data"]["likes"] == 1

    async with session_factory() as session:
        like_rows = await session.scalar(
            select(func.count()).select_from(CommunityPostLike)
        )
        like_count = await session.scalar(
            select(CommunityPost.like_count).where(CommunityPost.id == post["id"])
        )
    assert like_rows == 1
    assert like_count == 1

    detail = await client.get(f"{POSTS}/{post['id']}", headers=liker["headers"])
    assert detail.status_code == 200
    assert detail.json()["data"]["likedByMe"] is True
    assert detail.json()["data"]["likes"] == 1

    listing = await client.get(POSTS, headers=liker["headers"])
    item = next(item for item in listing.json()["data"]["list"] if item["id"] == post["id"])
    assert item["likedByMe"] is True
    assert item["likes"] == 1

    # 访客与作者视角：计数相同，但「我点过赞」为 false
    anonymous = await client.get(POSTS)
    anon_item = next(
        item for item in anonymous.json()["data"]["list"] if item["id"] == post["id"]
    )
    assert anon_item["likes"] == 1
    assert anon_item["likedByMe"] is False

    author_detail = await client.get(f"{POSTS}/{post['id']}", headers=author["headers"])
    assert author_detail.json()["data"]["likedByMe"] is False


async def test_unlike_is_idempotent_and_never_negative(client, user_factory):
    author = await user_factory(phone="13900000203", nickname="作者二")
    liker = await user_factory(phone="13900000204", nickname="点赞者二")
    post = await _create_post(client, author["headers"], title="取消点赞测试")

    # 未点赞直接取消：幂等返回 0
    before = await _unlike(client, post["id"], liker["headers"])
    assert before.status_code == 200
    assert before.json()["data"] == {"postId": post["id"], "liked": False, "likes": 0}

    await _like(client, post["id"], liker["headers"])
    after = await _unlike(client, post["id"], liker["headers"])
    assert after.status_code == 200
    assert after.json()["data"]["liked"] is False
    assert after.json()["data"]["likes"] == 0

    # 重复取消不会把计数减成负数
    again = await _unlike(client, post["id"], liker["headers"])
    assert again.json()["data"]["likes"] == 0


async def test_two_users_like_independently(client, user_factory):
    author = await user_factory(phone="13900000205", nickname="作者三")
    first = await user_factory(phone="13900000206", nickname="点赞甲")
    second = await user_factory(phone="13900000207", nickname="点赞乙")
    post = await _create_post(client, author["headers"], title="两人点赞")

    await _like(client, post["id"], first["headers"])
    result = await _like(client, post["id"], second["headers"])
    assert result.json()["data"]["likes"] == 2

    first_detail = await client.get(f"{POSTS}/{post['id']}", headers=first["headers"])
    second_detail = await client.get(f"{POSTS}/{post['id']}", headers=second["headers"])
    assert first_detail.json()["data"]["likedByMe"] is True
    assert second_detail.json()["data"]["likedByMe"] is True

    # 甲取消后，乙的点赞仍在
    await _unlike(client, post["id"], first["headers"])
    latest = await client.get(f"{POSTS}/{post['id']}", headers=second["headers"])
    assert latest.json()["data"]["likes"] == 1
    assert latest.json()["data"]["likedByMe"] is True


async def test_pending_post_cannot_be_liked(client, user_factory):
    author = await user_factory(phone="13900000208", nickname="待审作者")
    # 触发规则 flag：正文包含疑似联系方式，帖子落库为 PENDING
    post = await _create_post(
        client,
        author["headers"],
        title="待审核帖子",
        body="想咨询的同学可以加微信联系我，一起交流面经。",
    )
    assert post["status"] == "PENDING"

    response = await _like(client, post["id"], author["headers"])
    assert response.status_code == 403
    assert response.json()["code"] == 80006


async def test_like_missing_post_and_anonymous(client, user_factory):
    user = await user_factory(phone="13900000209", nickname="访客测试")

    missing = await _like(client, "not-a-real-post", user["headers"])
    assert missing.status_code == 404
    assert missing.json()["code"] == 80001

    post = await _create_post(client, user["headers"], title="未登录点赞")
    anonymous = await client.put(f"{POSTS}/{post['id']}/like")
    assert anonymous.status_code == 401
    assert anonymous.json()["code"] == 20001
