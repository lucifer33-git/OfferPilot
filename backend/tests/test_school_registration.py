"""三校注册：邀请码定校、学号规则、分校名额互不影响。"""

from __future__ import annotations

from sqlalchemy import select

from app.core.config import Settings, settings
from app.models import User
from tests.helpers import API, PASSWORD

SCHOOL_CODES = "sufe-2026,bupt-2026,whut-2026"

SUFE_ID = "2026111901"
BUPT_ID = "2026111902"
# WHUT：10 + 两位年份 26 + 6 位编号，共 10 位
WHUT_ID = "1026190301"


def _setup_codes(monkeypatch):
    monkeypatch.setattr(settings, "beta_invite_codes", SCHOOL_CODES)
    monkeypatch.setattr(settings, "registration_mode", "both")
    monkeypatch.setattr(
        settings, "school_seat_limits", '{"SUFE": 1000, "BUPT": 500, "WHUT": 500}'
    )
    monkeypatch.setattr(settings, "beta_seat_limit", 2000)


def _payload(student_id: str, invite_code: str) -> dict:
    return {
        "method": "student_id",
        "student_id": student_id,
        "password": PASSWORD,
        "nickname": "三校用户",
        "invite_code": invite_code,
        "agree_terms": True,
    }


async def _student_user(session_factory, user_id: str) -> User:
    async with session_factory() as session:
        return await session.scalar(select(User).where(User.id == user_id))


def test_default_seat_limits_are_1000_500_500():
    """海报口径：上财 1000 + 北邮 500 + 武汉理工 500，总计 2000。"""
    assert Settings.model_fields["beta_seat_limit"].default == 2000
    assert (
        Settings.model_fields["school_seat_limits"].default
        == '{"SUFE": 1000, "BUPT": 500, "WHUT": 500}'
    )


async def test_registration_status_reports_new_quota_boundary(client, monkeypatch):
    _setup_codes(monkeypatch)
    response = await client.get(f"{API}/auth/registration-status")
    data = response.json()["data"]
    assert data["seat_limit"] == 2000
    schools = {item["school_code"]: item for item in data["schools"]}
    assert schools["SUFE"]["seat_limit"] == 1000
    assert schools["SUFE"]["seats_remaining"] == 1000
    assert schools["BUPT"]["seat_limit"] == 500
    assert schools["BUPT"]["seats_remaining"] == 500
    assert schools["WHUT"]["seat_limit"] == 500
    assert schools["WHUT"]["seats_remaining"] == 500


async def test_three_schools_register_with_own_rules(client, session_factory, monkeypatch):
    _setup_codes(monkeypatch)

    cases = [
        (SUFE_ID, "sufe-2026", "SUFE"),
        (BUPT_ID, "bupt-2026", "BUPT"),
        (WHUT_ID, "whut-2026", "WHUT"),
    ]
    for student_id, invite, school in cases:
        response = await client.post(
            f"{API}/auth/register", json=_payload(student_id, invite)
        )
        assert response.status_code == 201, response.text
        data = response.json()["data"]
        assert data["user"]["school_code"] == school
        user = await _student_user(session_factory, data["user"]["id"])
        assert user.school_code == school
        assert user.student_id == student_id

        profile = await client.get(
            f"{API}/users/me",
            headers={"Authorization": f"Bearer {data['tokens']['access_token']}"},
        )
        assert profile.json()["data"]["user"]["school_code"] == school

        login = await client.post(
            f"{API}/auth/login",
            json={"student_id": student_id, "password": PASSWORD},
        )
        assert login.status_code == 200, login.text
        assert login.json()["data"]["user"]["school_code"] == school


async def test_school_rules_reject_other_school_ids(client, monkeypatch):
    _setup_codes(monkeypatch)

    # 北邮邀请码 + 武汉理工学号：必须拒绝（学号规则属于 WHUT）
    wrong = await client.post(
        f"{API}/auth/register", json=_payload(WHUT_ID, "bupt-2026")
    )
    assert wrong.status_code == 422, wrong.text
    assert wrong.json()["code"] == 30007

    # SUFE 邀请码 + WHUT 学号同样拒绝
    wrong_sufe = await client.post(
        f"{API}/auth/register", json=_payload(WHUT_ID, "sufe-2026")
    )
    assert wrong_sufe.json()["code"] == 30007

    # WHUT 邀请码 + 上财风格学号拒绝
    wrong_whut = await client.post(
        f"{API}/auth/register", json=_payload(SUFE_ID, "whut-2026")
    )
    assert wrong_whut.json()["code"] == 30007


async def test_school_quota_is_isolated(client, session_factory, monkeypatch):
    _setup_codes(monkeypatch)
    monkeypatch.setattr(
        settings, "school_seat_limits", '{"SUFE": 1, "BUPT": 1, "WHUT": 1}'
    )

    first = await client.post(
        f"{API}/auth/register", json=_payload(SUFE_ID, "sufe-2026")
    )
    assert first.status_code == 201, first.text

    full = await client.post(
        f"{API}/auth/register", json=_payload("2026111903", "sufe-2026")
    )
    assert full.status_code == 409, full.text
    assert full.json()["code"] == 30014
    assert "SUFE" in full.json()["message"]

    # 上财满额不影响北邮注册
    other_school = await client.post(
        f"{API}/auth/register", json=_payload(BUPT_ID, "bupt-2026")
    )
    assert other_school.status_code == 201, other_school.text

    status = await client.get(f"{API}/auth/registration-status")
    schools = {item["school_code"]: item for item in status.json()["data"]["schools"]}
    assert schools["SUFE"]["registered_users"] == 1
    assert schools["SUFE"]["seats_remaining"] == 0
    assert schools["BUPT"]["registered_users"] == 1
    assert schools["BUPT"]["seats_remaining"] == 0
    assert schools["WHUT"]["seats_remaining"] == 1


async def test_disabled_invite_code_has_distinct_error(client, monkeypatch):
    _setup_codes(monkeypatch)
    monkeypatch.setattr(settings, "beta_invite_codes_disabled", "bupt-2026")

    response = await client.post(
        f"{API}/auth/register", json=_payload(BUPT_ID, "bupt-2026")
    )
    assert response.status_code == 403
    assert response.json()["code"] == 30013
