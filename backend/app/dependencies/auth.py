"""鉴权依赖：从 `Authorization: Bearer <access_token>` 解析当前登录用户。

约定（docs/api/10-auth.md §7）：
- 缺失令牌 → 401 / 20001，并带 `WWW-Authenticate`；
- 令牌无效 / 类型不符 / 会话已撤销 → 401 / 20002；
- 令牌过期 → 401 / 20003；
- 账号被禁用 → 403 / 20006。
"""

from __future__ import annotations

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.db.session import get_db
from app.models import User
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
