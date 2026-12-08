# require_role

角色校验装饰器：当前用户拥有指定角色之一才放行，否则返回 `401/403`。

## 用途

- 管理接口、运营接口的 RBAC 控制，例如仅允许 `admin`、`operator` 访问。
- 同时完成「是否登录」与「角色是否足够」两步校验，可单独使用。
- 兼容两种用户结构：`dict`（如 `{"roles": ["admin"]}`）与带 `role` / `roles` 属性的对象。
- 支持 `async` / `sync`。

## 实现

```python
import inspect
from functools import wraps

from fastapi import HTTPException, Request


def _roles_of(user: object) -> set[str]:
    """兼容 dict 与对象两种用户结构，统一取出角色集合。"""
    if isinstance(user, dict):
        roles = user.get("roles") or user.get("role") or []
    else:
        roles = getattr(user, "roles", None) or getattr(user, "role", None) or []
    if isinstance(roles, str):
        return {roles}
    # ORM 场景下角色可能是对象，优先取 name 属性
    return {str(getattr(role, "name", role)) for role in roles}


def _get_request(args, kwargs) -> Request:
    """从 handler 的实参中取出 Request，找不到直接报错提示写法问题。"""
    request = kwargs.get("request")
    if isinstance(request, Request):
        return request
    request = next((arg for arg in args if isinstance(arg, Request)), None)
    if request is None:
        raise RuntimeError("require_role 要求被装饰函数声明 request: Request 参数")
    return request


def require_role(*roles: str):
    """
    要求当前用户拥有指定角色之一（满足任意一个即放行）。

    参数:
        *roles: 允许访问的角色名，例如 ("admin", "operator")。

    前置约定:
        认证中间件把当前用户写入 request.state.user；
        用户可以是 dict（{"id": 1, "roles": ["admin"]}）
        或带 role / roles 属性的对象。

    异常:
        HTTPException(401): 未登录。
        HTTPException(403): 已登录但角色不足。

    示例:
        @router.delete("/users/{user_id}")
        @require_role("admin")
        async def delete_user(user_id: int, request: Request): ...

    说明:
        - 角色名区分大小写。
        - 单个字符串角色和角色列表都支持。
    """
    if not roles:
        raise ValueError("require_role 至少需要指定一个角色")

    allowed = set(roles)

    def decorator(func):
        def _guard(args, kwargs) -> None:
            request = _get_request(args, kwargs)
            user = getattr(request.state, "user", None)
            if user is None:
                raise HTTPException(
                    status_code=401,
                    detail="Not authenticated",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            if _roles_of(user).isdisjoint(allowed):
                raise HTTPException(status_code=403, detail="Insufficient permissions")

        if inspect.iscoroutinefunction(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                _guard(args, kwargs)
                return await func(*args, **kwargs)
        else:
            @wraps(func)
            def wrapper(*args, **kwargs):
                _guard(args, kwargs)
                return func(*args, **kwargs)

        return wrapper

    return decorator
```

## 用法

```python
from fastapi import APIRouter, Request

from app.decorators.require_role import require_role

router = APIRouter()


@router.delete("/users/{user_id}")
@require_role("admin")  # 也支持 @require_role("admin", "operator")
async def delete_user(user_id: int, request: Request):
    return {"deleted": user_id}
```

## 说明

- 装饰器写在 `@router.get/delete/...` 的下面，确保路由注册的是包装后的函数。
- 角色来源可扩展：若你的用户模型是 `user.role: Role` 枚举，`_roles_of` 里的 `str(...)` 会得到枚举值，可按需调整。
- 本装饰器只做「角色命中判断」，不处理权限粒度（资源级 ACL）；那类场景建议用 `Depends` 写显式校验函数。
- 可与 `login_required` 叠加，但 `require_role` 自带 401 处理，通常单独使用即可。
