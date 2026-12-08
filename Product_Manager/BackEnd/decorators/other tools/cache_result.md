# cache_result

按参数缓存函数返回值的装饰器，支持 TTL 与条目上限，支持 `async` / `sync`。

## 用途

- 缓存热点查询结果（配置、字典表、榜单），减少数据库/下游压力。
- 按参数自动区分缓存 key，参数不同互不命中。
- 带 TTL 与简单 FIFO 淘汰，避免进程内存无限增长。

## 实现

```python
import inspect
import time
from functools import wraps
from typing import Any, Hashable

_MISSING = object()


def cache_result(ttl: float | None = 300.0, maxsize: int | None = 1024):
    """
    按参数缓存函数返回值（支持 TTL、async / sync）。

    参数:
        ttl:     缓存有效期，单位秒；None 表示永不过期。
        maxsize: 最大缓存条目数，超出时按写入顺序淘汰最旧一条；None 表示不限制。

    示例:
        @cache_result(ttl=60)
        async def get_hot_products(category: str):
            return await db.fetch_hot(category)

        @cache_result()  # 默认 TTL 300 秒
        def load_config(): ...

    说明:
        - 缓存 key 由位置参数和关键字参数共同生成，参数不同互不命中。
        - 不可哈希的参数（dict、Pydantic 模型等）退化为 repr 作为 key，
          语义相同但对象不同的参数可能不会命中。
        - 进程内缓存，多实例不共享；并发首次调用可能重复计算（无 single-flight 锁）。
        - 可通过 wrapper.cache_clear() 手动清空该函数的缓存。
    """
    def decorator(func):
        cache: dict[Hashable, tuple[float, Any]] = {}

        def _key(args, kwargs) -> Hashable:
            candidate = (args, tuple(sorted(kwargs.items())))
            try:
                hash(candidate)
                return candidate
            except TypeError:
                return repr(candidate)

        def _get(key: Hashable) -> Any:
            item = cache.get(key, _MISSING)
            if item is _MISSING:
                return _MISSING
            created, value = item
            if ttl is not None and time.monotonic() - created > ttl:
                cache.pop(key, None)
                return _MISSING
            return value

        def _set(key: Hashable, value: Any) -> None:
            if maxsize is not None and key not in cache and len(cache) >= maxsize:
                cache.pop(next(iter(cache)))  # 淘汰最早写入的条目
            cache[key] = (time.monotonic(), value)

        if inspect.iscoroutinefunction(func):
            @wraps(func)
            async def wrapper(*args, **kwargs):
                key = _key(args, kwargs)
                cached = _get(key)
                if cached is not _MISSING:
                    return cached
                result = await func(*args, **kwargs)
                _set(key, result)
                return result
        else:
            @wraps(func)
            def wrapper(*args, **kwargs):
                key = _key(args, kwargs)
                cached = _get(key)
                if cached is not _MISSING:
                    return cached
                result = func(*args, **kwargs)
                _set(key, result)
                return result

        wrapper.cache_clear = cache.clear
        return wrapper

    return decorator
```

## 用法

```python
from app.decorators.cache_result import cache_result


@cache_result(ttl=60)
async def get_hot_products(category: str) -> list[dict]:
    # 只会在缓存未命中时执行
    return await db.fetch_hot(category)


# 需要刷新时手动清空
get_hot_products.cache_clear()
```

配合 FastAPI：

```python
@router.get("/products/hot")
async def hot_products(category: str):
    return await get_hot_products(category)
```

## 说明

- 缓存的是**返回值**，不是协程；`await` 完成后才写入，多个请求同时首次调用会各算一次。
- `None`、空列表等返回值同样会被缓存（用哨兵对象区分「未命中」）。
- 方法（带 `self`）也能用，但 `self` 会进入 key，长生命周期对象搭配短 TTL 更安全。
- 数据一致性要求高或需要跨实例共享时，请用 Redis 缓存，并显式设计失效策略。
- `maxsize` 的淘汰策略是 FIFO（按写入顺序），不是 LRU。
