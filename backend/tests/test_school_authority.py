"""学校权威值：资料与社区对外展示只认 `users.school_code`。

背景：`student_profiles.school` 曾是自由文本，用户可填任意校名（线上出现过
「奶京奶龙大学」）。改为由注册邀请码决定的只读属性后：
- PATCH 资料传 `school` / `school_code` 直接 422/10001，不落库；
- 对外学校名一律取 `users.school_code` 的三校映射，`school_code` 为空时
  才回退历史画像文本（列保留作兜底）；
- 社区作者卡片（列表 / 详情）与资料响应共用同一套解析逻辑。
"""

from __future__ import annotations

from sqlalchemy import select

from app.models import CommunityPost, StudentProfile, User

API = "/api/v1"
ME = f"{API}/users/me"


async def _seed_school(
    session_factory,
    user_id: str,
    *,
    school_code: str | None,
    school_text: str | None,
) -> None:
    """直接改库模拟历史数据：画像里留着脏校名，users.school_code 才是权威值。"""
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.id == user_id))
        user.school_code = school_code
        profile = await session.scalar(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        )
        if profile is None:
            profile = StudentProfile(
                user_id=user_id, target_industries=[], target_job_titles=[]
            )
            session.add(profile)
        profile.school = school_text
        await session.commit()


async def test_profile_rejects_school_write(client, user_factory):
    me = await user_factory(phone="13900000201")

    for payload in ({"school": "奶京奶龙大学"}, {"school_code": "BUPT"}):
        response = await client.patch(ME, json=payload, headers=me["headers"])
        assert response.status_code == 422, response.text
        body = response.json()
        assert body["code"] == 10001
        assert body["data"]["errors"][0]["code"] == "extra_forbidden"

    # 拒绝写入后，权威值仍是邀请码写入的 SUFE
    current = await client.get(ME, headers=me["headers"])
    user = current.json()["data"]["user"]
    assert user["school"] == "上海财经大学"
    assert user["school_code"] == "SUFE"


async def test_profile_school_prefers_school_code(client, user_factory, session_factory):
    me = await user_factory(phone="13900000202")
    await _seed_school(
        session_factory, me["id"], school_code="BUPT", school_text="奶京奶龙大学"
    )

    response = await client.get(ME, headers=me["headers"])
    user = response.json()["data"]["user"]
    assert user["school"] == "北京邮电大学"
    assert user["profile_completeness"] >= 10


async def test_profile_school_falls_back_to_legacy_text(
    client, user_factory, session_factory
):
    me = await user_factory(phone="13900000203")
    await _seed_school(
        session_factory, me["id"], school_code=None, school_text="武汉理工大学"
    )

    response = await client.get(ME, headers=me["headers"])
    assert response.json()["data"]["user"]["school"] == "武汉理工大学"


async def test_community_author_school_uses_school_code(
    client, user_factory, session_factory
):
    me = await user_factory(phone="13900000204", nickname="社区作者")
    await _seed_school(
        session_factory, me["id"], school_code="BUPT", school_text="奶京奶龙大学"
    )
    async with session_factory() as session:
        session.add(
            CommunityPost(
                id="post-school-1",
                user_id=me["id"],
                title="秋招复盘",
                body="正文",
                tags=[],
                status="PUBLISHED",
                reply_count=0,
                like_count=0,
            )
        )
        await session.commit()

    listed = await client.get(f"{API}/community/posts", headers=me["headers"])
    assert listed.status_code == 200, listed.text
    item = next(
        post for post in listed.json()["data"]["list"] if post["id"] == "post-school-1"
    )
    assert item["author"]["school"] == "北京邮电大学"

    detail = await client.get(
        f"{API}/community/posts/post-school-1", headers=me["headers"]
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["author"]["school"] == "北京邮电大学"
