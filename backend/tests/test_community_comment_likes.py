"""社区评论点赞：幂等、计数、可见性与权限边界（全离线）。"""

from __future__ import annotations

from sqlalchemy import func, select

from app.models import CommunityCommentLike

API = "/api/v1"
POSTS = f"{API}/community/posts"


async def _create_post(client, headers, *, title: str = "评论点赞测试帖"):
    response = await client.post(
        POSTS,
        json={
            "title": title,
            "body": "记录一次秋招复盘，重点是项目复盘与技能补齐计划。",
            "tags": ["测试"],
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["post"]


async def _create_comment(
    client, headers, post_id: str, *, body: str = "感谢分享，SQL 部分很有帮助。"
):
    response = await client.post(
        f"{POSTS}/{post_id}/comments", json={"body": body}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]["comment"]


async def _like_comment(client, comment_id: str, headers):
    return await client.put(f"{API}/community/comments/{comment_id}/like", headers=headers)


async def _unlike_comment(client, comment_id: str, headers):
    return await client.delete(
        f"{API}/community/comments/{comment_id}/like", headers=headers
    )


async def test_comment_like_is_idempotent_and_visible_to_liker(
    client, user_factory, session_factory
):
    author = await user_factory(phone="13900000301", nickname="楼主")
    commenter = await user_factory(phone="13900000302", nickname="评论者")
    liker = await user_factory(phone="13900000303", nickname="点赞者")

    post = await _create_post(client, author["headers"])
    comment = await _create_comment(client, commenter["headers"], post["id"])
    assert comment["likes"] == 0
    assert comment["likedByMe"] is False

    first = await _like_comment(client, comment["id"], liker["headers"])
    assert first.status_code == 200, first.text
    assert first.json()["data"] == {
        "commentId": comment["id"],
        "liked": True,
        "likes": 1,
    }

    # 重复点赞：不报错、不重复计数
    second = await _like_comment(client, comment["id"], liker["headers"])
    assert second.status_code == 200, second.text
    assert second.json()["data"]["liked"] is True
    assert second.json()["data"]["likes"] == 1

    async with session_factory() as session:
        rows = await session.scalar(
            select(func.count()).select_from(CommunityCommentLike)
        )
    assert rows == 1

    detail = await client.get(f"{POSTS}/{post['id']}", headers=liker["headers"])
    reply = detail.json()["data"]["replies"][0]
    assert reply["likes"] == 1
    assert reply["likedByMe"] is True

    # 作者 / 评论者 / 访客视角：计数相同，但「我点过赞」为 false
    for headers in (author["headers"], commenter["headers"]):
        view = await client.get(f"{POSTS}/{post['id']}", headers=headers)
        assert view.json()["data"]["replies"][0]["likedByMe"] is False

    anonymous = await client.get(f"{POSTS}/{post['id']}")
    anon_reply = anonymous.json()["data"]["replies"][0]
    assert anon_reply["likes"] == 1
    assert anon_reply["likedByMe"] is False


async def test_unlike_comment_is_idempotent_and_never_negative(client, user_factory):
    author = await user_factory(phone="13900000304", nickname="楼主二")
    liker = await user_factory(phone="13900000305", nickname="点赞者二")

    post = await _create_post(client, author["headers"], title="评论取消点赞")
    comment = await _create_comment(client, author["headers"], post["id"])

    # 未点赞直接取消：幂等返回 0
    before = await _unlike_comment(client, comment["id"], liker["headers"])
    assert before.status_code == 200
    assert before.json()["data"] == {
        "commentId": comment["id"],
        "liked": False,
        "likes": 0,
    }

    await _like_comment(client, comment["id"], liker["headers"])
    after = await _unlike_comment(client, comment["id"], liker["headers"])
    assert after.status_code == 200
    assert after.json()["data"]["liked"] is False
    assert after.json()["data"]["likes"] == 0

    again = await _unlike_comment(client, comment["id"], liker["headers"])
    assert again.json()["data"]["likes"] == 0


async def test_two_users_like_comment_independently(client, user_factory):
    author = await user_factory(phone="13900000306", nickname="楼主三")
    first = await user_factory(phone="13900000307", nickname="点赞甲")
    second = await user_factory(phone="13900000308", nickname="点赞乙")

    post = await _create_post(client, author["headers"], title="两人赞评论")
    comment = await _create_comment(client, author["headers"], post["id"])

    await _like_comment(client, comment["id"], first["headers"])
    result = await _like_comment(client, comment["id"], second["headers"])
    assert result.json()["data"]["likes"] == 2

    await _unlike_comment(client, comment["id"], first["headers"])
    latest = await client.get(f"{POSTS}/{post['id']}", headers=second["headers"])
    reply = latest.json()["data"]["replies"][0]
    assert reply["likes"] == 1
    assert reply["likedByMe"] is True


async def test_pending_comment_cannot_be_liked(client, user_factory):
    author = await user_factory(phone="13900000309", nickname="待审评论者")
    post = await _create_post(client, author["headers"], title="待审评论所在帖")
    # 规则 flag：包含疑似联系方式，评论落库为 PENDING
    comment = await _create_comment(
        client,
        author["headers"],
        post["id"],
        body="想咨询的同学可以加微信联系我，一起交流面经。",
    )
    assert comment["status"] == "PENDING"

    response = await _like_comment(client, comment["id"], author["headers"])
    assert response.status_code == 403
    assert response.json()["code"] == 80006


async def test_comment_like_missing_and_anonymous(client, user_factory):
    user = await user_factory(phone="13900000310", nickname="匿名测试")
    post = await _create_post(client, user["headers"], title="未登录赞评论")
    comment = await _create_comment(client, user["headers"], post["id"])

    missing = await _like_comment(client, "not-a-real-comment", user["headers"])
    assert missing.status_code == 404
    assert missing.json()["code"] == 80002

    anonymous = await client.put(f"{API}/community/comments/{comment['id']}/like")
    assert anonymous.status_code == 401
    assert anonymous.json()["code"] == 20001
