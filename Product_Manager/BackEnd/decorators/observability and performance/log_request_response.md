# log_request_response

接口请求 / 响应日志装饰器：记录请求行、返回内容或异常、耗时。

## 用途

- 快速排障：看清一次调用「请求了什么、返回了什么、报了什么错」。
- 适合接入阶段或问题接口的临时埋点，比全局中间件的日志更聚焦。
- 支持 `async` / `sync`，不影响响应模型与返回类型（原样透传）。

## 实现

```python
import inspect
import logging
import time
from functools import wraps

from fastapi import Request

logger = logging.getLogger("api.request")

_MAX_TEXT = 1000


def _short(value: object, limit: int = _MAX_TEXT) -> str:
    """转为受长度限制的可读字符串，避免大响应撑爆日志。"""
    text = repr(value)
    return text if len(text) <= limit else f"{text[:limit]}...(truncated)"


def _request_of(args, kwargs) -> Request | None:
    request = kwargs.get("request")
    if isinstance(request, Request):
        return request
    return next((arg for arg in args if isinstance(arg, Request)), None)


def log_request_response(func):
    """
    记录接口的请求信息与响应结果（支持 async / sync）。

    日志内容:
        - 请求: method、path、query、client ip
        - 成功: 返回值 repr（超过 1000 字符截断）
        - 失败: 状态码（HTTPException 取 status_code，其他异常按 500）+ detail
        - 耗时（毫秒）

    说明:
        - 不读取原始请求体，避免消费 body 流；需要记录 body 时在 handler 内自行处理。
        - 返回值 repr 可能包含敏感字段，生产环境请配合脱敏或只记录 id 类字段。
        - handler 需声明 request: Request 参数才能拿到请求信息，否则只记录函数名。

    示例:
        @router.post("/orders")
        @log_request_response
        async def create_order(request: Request, payload: OrderIn): ...
    """
    def _emit(
        request: Request | None,
        started: float,
        result: object = None,
        error: BaseException | None = None,
    ) -> None:
        elapsed_ms = (time.perf_counter() - started) * 1000
        if request is not None:
            client = request.client.host if request.client else "-"
            prefix = (
                f"{request.method} {request.url.path} "
                f"query={dict(request.query_params)} client={client}"
            )
        else:
            prefix = func.__qualname__

        if error is None:
            logger.info("%s -> ok body=%s (%.1f ms)", prefix, _short(result), elapsed_ms)
            return

        status = getattr(error, "status_code", 500)
        detail = getattr(error, "detail", str(error))
        log = logger.error if status >= 500 else logger.warning
        log("%s -> %s detail=%s (%.1f ms)", prefix, status, detail, elapsed_ms)

    if inspect.iscoroutinefunction(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            request = _request_of(args, kwargs)
            started = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
            except Exception as exc:
                _emit(request, started, error=exc)
                raise
            _emit(request, started, result=result)
            return result
    else:
        @wraps(func)
        def wrapper(*args, **kwargs):
            request = _request_of(args, kwargs)
            started = time.perf_counter()
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                _emit(request, started, error=exc)
                raise
            _emit(request, started, result=result)
            return result

    return wrapper
```

## 用法

```python
from fastapi import APIRouter, Request

from app.decorators.log_request_response import log_request_response

router = APIRouter()


@router.get("/products/{product_id}")
@log_request_response
async def get_product(product_id: int, request: Request):
    return {"id": product_id, "name": "demo"}
```

输出示例：

```text
GET /products/42 query={} client=127.0.0.1 -> ok body={'id': 42, 'name': 'demo'} (3.2 ms)
GET /products/99 query={} client=127.0.0.1 -> 404 detail=Product not found (1.1 ms)
```

## 说明

- 装饰器写在 `@router.get(...)` 下面，保证路由注册的是包装后的函数。
- 只记录返回值（业务结果），不记录 FastAPI 后续序列化后的 JSON，响应模型不影响日志。
- 若要全局记录，优先用 `@app.middleware("http")`；本装饰器适合按接口开启。
- 记录耗时只是附带能力，需要精确性能分析请用 `log_execution_time` 或 APM。
