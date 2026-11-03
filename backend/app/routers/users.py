"""用户资料接口（当前仅实现 `GET /users/me`，用于验证 JWT 鉴权链路）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.errors import success
from app.dependencies.auth import get_current_user
from app.models import User
from app.services.auth import to_auth_user

router = APIRouter(prefix="/users", tags=["用户"])


@router.get("/me", summary="获取当前登录用户资料")
async def read_current_user(current_user: User = Depends(get_current_user)):
    return success({"user": to_auth_user(current_user).model_dump()})
