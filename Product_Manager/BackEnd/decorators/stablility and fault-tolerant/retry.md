# retry

指数退避重试装饰器，用于临时性故障（网络抖动、限流、连接超时）的自动恢复。

## 用途

- 调用第三方 API / 数据库偶发超时时自动重试。
- 指数退避 + 随机抖动，避免大量请求同时重试造成惊群。
- 支持 `async` / `sync`，可直接叠加在 FastAPI 路由或服务层函数上。
- 只对**幂等**操作使用（查询、读取）；支付、下单等写操作不要重试，避免重复扣款/重复下单。

## 实现

```python
import asyncio
import inspect
import logging
import random
import time
from functools import wraps

logger = logging.getLogger(__name__)


def retry(
    max_attempts: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 10.0,
    exceptions: tuple[type[BaseException], ...] = (Exception,),
    jitter: bool = True,
):
    """
    指数退避重试装饰器（支持 async / sync）。

    参数:
        max_attempts: 最大尝试次数（含首次调用），默认 3。
        base_delay:   第一次重试前等待秒数，之后按 2 的幂增长（0.5 -> 1 -> 2 ...）。
        max_delay:    单次等待上限，单位秒，默认 10。
        exceptions:   触发重试的异常类型，生产环境建议收窄，如 (httpx.TimeoutException,)。
        jitter:       是否给等待时间加随机抖动，默认开启。

    异常:
        最后一次仍失败时原样抛出，不做二次包装。

    示例:
        @retry(max_attempts=3, exceptions=(httpx.TimeoutException, ConnectionError))
        async def fetch_profile(user_id: int): ...
    """
    if max_attempts < 1:
        raise ValueError("max_attempts 必须 >= 1")

    def decorator(func):
        def _delay(attempt: int) -> float:
            delay = min(base_delay * 2 ** (attempt - 1), max_delay)
            return random.uniform(0, delay) if jitter else delay

        def _log_failure(attempt: int, exc: BaseException, delay: float) -> None:
            logger.warning(
                "%s 第 %d/%d 次失败: %r，%.2fs 后重试",
                func.__qualname__, attempt, max_attempts, exc, delay,
            )

        if inspect.iscoroutinefunction(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                for attempt in range(1, max_attempts + 1):
                    try:
                        return await func(*args, **kwargs)
                    except exceptions as exc:
                        if attempt == max_attempts:
                            raise
                        delay = _delay(attempt)
                        _log_failure(attempt, exc, delay)
                        await asyncio.sleep(delay)
        else:
            @wraps(func)
            def wrapper(*args, **kwargs):
                for attempt in range(1, max_attempts + 1):
                    try:
                        return func(*args, **kwargs)
                    except exceptions as exc:
                        if attempt == max_attempts:
                            raise
                        delay = _delay(attempt)
                        _log_failure(attempt, exc, delay)
                        time.sleep(delay)

        return wrapper

    return decorator
```

## 用法

```python
import httpx
from fastapi import APIRouter, HTTPException

from app.decorators.retry import retry

router = APIRouter()


@router.get("/github/{owner}")
@retry(max_attempts=3, exceptions=(httpx.TimeoutException, httpx.ConnectError))
async def github_profile(owner: str):
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"https://api.github.com/users/{owner}", timeout=3)
    if resp.status_code >= 500:
        raise httpx.HTTPStatusError("upstream error", request=resp.request, response=resp)
    return resp.json()
```

## 说明

- 等待序列：`base_delay * 2^(n-1)`，再与 `max_delay` 取小；开启 `jitter` 时为 `uniform(0, delay)`。
- 默认 `exceptions=(Exception,)` 只是兜底，会把业务异常也重试，正式代码请显式收窄到网络类异常。
- 重试发生在请求处理内部，用户会感知到额外延迟；对响应时间敏感的接口请控制 `max_attempts` 和 `max_delay`。
- 需要跨进程/跨服务重试或持久化重试时，应使用消息队列，而不是本装饰器。
