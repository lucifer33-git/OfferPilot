# login_required

登录校验装饰器：`request.state.user` 存在才放行，否则返回 `401`。

## 用途

- 给接口快速加「必须登录」保护，无需逐个注入 `Depends`。
- 与认证中间件配合：中间件解析 Token 并把用户写入 `request.state.user`，装饰器只做非空判断。
- 支持 `async` / `sync`，用户对象类型不限（ORM 实体、dict、dataclass 均可）。

## 实现

```python
import inspect
from functools import wraps

from fastapi import HTTPException, Request


def _get_request(args, kwargs) -> Request:
    """从 handler 的实参中取出 Request，找不到直接报错提示写法问题。"""
    request = kwargs.get("request")
    if isinstance(request, Request):
        return request
    request = next((arg for arg in args if isinstance(arg, Request)), None)
    if request is None:
        raise RuntimeError("login_required 要求被装饰函数声明 request: Request 参数")
    return request


def login_required(func):
    """
    要求接口已登录：request.state.user 不为空才放行（支持 async / sync）。

    前置约定:
        由认证中间件或依赖项把当前用户写入 request.state.user；
        用户对象类型不限，本装饰器只做非空校验。

    异常:
        HTTPException(401): 未登录，响应头带 WWW-Authenticate: Bearer。

    示例:
        @router.get("/me")
        @login_required
        async def me(request: Request):
            return request.state.user

    说明:
        - 装饰器必须写在 @router.get 等路由装饰器下面。
        - FastAPI 也可用 Depends(get_current_user) 实现，二者选其一即可。
    """
    def _guard(args, kwargs) -> None:
        request = _get_request(args, kwargs)
        if getattr(request.state, "user", None) is None:
            raise HTTPException(
                status_code=401,
                detail="Not authenticated",
                headers={"WWW-Authenticate": "Bearer"},
            )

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
```

## 用法

```python
from fastapi import APIRouter, Request

from app.decorators.login_required import login_required

router = APIRouter()


@router.get("/me")
@login_required
async def me(request: Request):
    return request.state.user
```

配套的认证中间件示意（片段）：

```python
@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    request.state.user = decode_token(token) if token else None
    return await call_next(request)
```

## 说明

- 依赖 `request.state.user` 这一约定；如果你的项目把用户放在别处（如 `request.state.current_user`），改 `_guard` 一行即可。
- 装饰器不解析 Token、不查库，鉴权逻辑收敛在中间件或依赖中，职责更清晰。
- 未声明 `Request` 参数的 handler 使用本装饰器会抛 `RuntimeError`，属于使用错误而非业务异常。
- 需要角色/权限控制时，配合 `require_role` 使用。
