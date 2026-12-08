# rate_limit

基于滑动窗口的接口限流装饰器，超限返回 `429 Too Many Requests`。

## 用途

- 防止单个 IP 高频调用接口（刷接口、爬虫、恶意重放）。
- 保护昂贵的下游操作（搜索、导出、AI 调用、第三方 API）。
- 零依赖的进程内实现，适合单实例或本地开发；多实例部署请换成 Redis 计数。
- 支持 `async` / `sync` 接口，直接叠加在 FastAPI 路由上即可。

## 实现

```python
import inspect
import time
from collections import defaultdict, deque
from functools import wraps

from fastapi import HTTPException, Request


def rate_limit(max_calls: int, period: float = 60.0):
    """
    滑动窗口限流装饰器（支持 async / sync 接口）。

    参数:
        max_calls: 窗口内允许的最大请求次数。
        period:    窗口长度，单位秒，默认 60。

    异常:
        HTTPException(429): 超过阈值，响应头 Retry-After 给出建议等待秒数。

    示例:
        @router.get("/search")
        @rate_limit(max_calls=30, period=60)
        async def search(request: Request, q: str): ...
    """
    # key(客户端 IP) -> 窗口内的调用时间戳，deque 保证按时间递增
    hits: dict[str, deque[float]] = defaultdict(deque)

    def _check(key: str) -> None:
        now = time.monotonic()  # 单调时钟，不受系统时间调整影响
        window = hits[key]
        while window and now - window[0] >= period:
            window.popleft()
        if len(window) >= max_calls:
            retry_after = int(period - (now - window[0])) + 1
            raise HTTPException(
                status_code=429,
                detail="Too many requests",
                headers={"Retry-After": str(retry_after)},
            )
        window.append(now)

    def decorator(func):
        def _key(args, kwargs) -> str:
            request = kwargs.get("request") or next(
                (arg for arg in args if isinstance(arg, Request)), None
            )
            return request.client.host if request and request.client else "global"

        if inspect.iscoroutinefunction(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                _check(_key(args, kwargs))
                return await func(*args, **kwargs)
        else:
            @wraps(func)
            def wrapper(*args, **kwargs):
                _check(_key(args, kwargs))
                return func(*args, **kwargs)

        return wrapper

    return decorator
```

## 用法

```python
from fastapi import APIRouter, Request

from app.decorators.rate_limit import rate_limit

router = APIRouter()


@router.get("/search")
@rate_limit(max_calls=30, period=60)  # 每个 IP 每分钟最多 30 次
async def search(request: Request, q: str):
    return {"q": q}
```

装饰器必须写在 `@router.get(...)` 的**下面**（更靠近函数），否则路由注册的是未被包装的原函数，限流不会生效。

## 说明

- 计数 key 优先取 `request.client.host`；handler 未声明 `Request` 参数时退化为函数级全局限流。
- 每个装饰实例（即每次 `@rate_limit(...)`）维护独立计数器，不同接口互不影响。
- 计数保存在进程内存，重启即清空，多 worker 之间不共享；需要分布式限流时把 `_check` 的存储换成 Redis（`INCR` + `EXPIRE`）。
- 长期运行且来源 IP 很多时，`hits` 会持续增长，建议定期清理过期 key 或在网关层限流。
