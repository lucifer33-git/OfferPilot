"""鉴权依赖：从 `Authorization: Bearer <access_token>` 解析当前登录用户。

约定（docs/api/10-auth.md §7）：
- 缺失令牌 → 401 / 20001，并带 `WWW-Authenticate`；
- 令牌无效 / 类型不符 / 会话已撤销 → 401 / 20002；
- 令牌过期 → 401 / 20003；
- 账号被禁用 → 403 / 20006。

另提供 `get_current_user_optional`：访客可读接口用，缺令牌返回 None，
但只要携带了 Authorization 就必须校验通过（避免用坏令牌绕过登录态）。
"""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.db.session import get_db
from app.models import User, UserRole
from app.services.auth import authenticate_access_token

# auto_error=False：缺令牌时由本模块统一抛业务错误，而不是 FastAPI 默认的 403
bearer_scheme = HTTPBearer(auto_error=False, description="登录 / 注册返回的 access_token")


def _unauthorized() -> ApiError:
    return ApiError(20001, headers={"WWW-Authenticate": 'Bearer realm="api"'})


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """受保护接口的依赖：返回当前登录用户，失败直接抛业务异常。"""
    if credentials is None or not credentials.credentials.strip():
        raise _unauthorized()
    return await authenticate_access_token(db, credentials.credentials)


async def get_current_user_optional(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """可选鉴权：未携带 Authorization 返回 None；携带则必须有效。"""
    if credentials is None:
        if request.headers.get("Authorization"):
            raise _unauthorized()
        return None
    if not credentials.credentials.strip():
        raise _unauthorized()
    return await authenticate_access_token(db, credentials.credentials)


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """普通管理接口：SCHOOL_ADMIN / SUPER_ADMIN 均可，否则 403 / 20008。

    历史残留 `role=ADMIN` 不在放行集合内，按权限不足拒绝（不会 500）。
    """
    if current_user.role not in UserRole.ADMIN_ROLES:
        raise ApiError(20008, "仅管理员可执行该操作")
    return current_user


async def require_super_admin(current_user: User = Depends(get_current_user)) -> User:
    """管理员管理接口：仅 SUPER_ADMIN，否则 403 / 20008。"""
    if current_user.role != UserRole.SUPER_ADMIN:
        raise ApiError(20008, "仅超级管理员可执行该操作")
    return current_user

