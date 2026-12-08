# log_execution_time

函数 / 接口执行耗时日志装饰器，异常时也会输出耗时。

## 用途

- 快速发现慢接口、慢依赖调用。
- 无侵入地给某个 handler 或服务函数加计时，返回值与异常原样透传。
- 使用 `time.perf_counter()`，高精度且不受系统时钟回拨影响。

## 实现

```python
import inspect
import logging
import time
from functools import wraps

logger = logging.getLogger("api.timer")


def log_execution_time(func):
    """
    记录函数/接口执行耗时（毫秒），支持 async / sync。

    特点:
        - 使用 time.perf_counter() 计时。
        - 在 finally 中记录，即使函数抛异常也会输出耗时。

    示例:
        @router.get("/report")
        @log_execution_time
        async def report(): ...
    """
    if inspect.iscoroutinefunction(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            started = time.perf_counter()
            try:
                return await func(*args, **kwargs)
            finally:
                elapsed_ms = (time.perf_counter() - started) * 1000
                logger.info("%s took %.1f ms", func.__qualname__, elapsed_ms)
    else:
        @wraps(func)
        def wrapper(*args, **kwargs):
            started = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = (time.perf_counter() - started) * 1000
                logger.info("%s took %.1f ms", func.__qualname__, elapsed_ms)

    return wrapper
```

## 用法

```python
from fastapi import APIRouter

from app.decorators.log_execution_time import log_execution_time

router = APIRouter()


@router.get("/report")
@log_execution_time
async def build_report():
    ...
    return {"ok": True}
```

输出示例：

```text
build_report took 182.4 ms
```

## 说明

- 装饰器写在 `@router.get(...)` 下面，保证路由注册的是包装后的函数。
- 日志 logger 名为 `api.timer`，可通过 `logging.getLogger("api.timer")` 单独调整级别/输出。
- 只做计时，不做阈值告警；需要「超过 N ms 才记录」时，把 `logger.info` 换成条件判断即可。
- 全站耗时统计优先用中间件或 APM，本装饰器适合定位单个函数。
