# singleton

类装饰器：保证一个类在进程内只被实例化一次。

## 用途

- 配置对象、数据库连接池、HTTP 客户端、缓存管理器等「全局只该有一份」的组件。
- 零依赖、一行装饰即可，适合脚本或小型服务。
- FastAPI 项目中更推荐用 `lru_cache` + `Depends` 实现单例，见文末替代方案。

## 实现

```python
from functools import wraps
from typing import Any, Callable, TypeVar

T = TypeVar("T")


def singleton(cls: type[T]) -> Callable[..., T]:
    """
    类装饰器：保证一个类只被实例化一次（进程内单例）。

    参数:
        cls: 被装饰的类。

    返回:
        工厂函数：首次调用时创建实例，之后始终返回同一实例，
        __init__ 只会执行一次。

    示例:
        @singleton
        class Settings:
            def __init__(self) -> None:
                self.dsn = "postgresql://localhost/app"

        assert Settings() is Settings()

    注意:
        - 仅在当前进程内唯一；uvicorn/gunicorn 多 worker 会各有一份实例。
        - 返回的是函数而非原类，isinstance 判断和继承会失效；
          需要保留类语义时直接用模块级实例：settings = Settings()。
    """
    instances: dict[type, Any] = {}

    @wraps(cls, updated=())
    def get_instance(*args, **kwargs) -> T:
        if cls not in instances:
            instances[cls] = cls(*args, **kwargs)
        return instances[cls]

    return get_instance
```

## 用法

```python
from app.decorators.singleton import singleton


@singleton
class HttpClient:
    def __init__(self) -> None:
        self.base_url = "https://api.example.com"

    def get(self, path: str) -> dict:
        ...


client_a = HttpClient()
client_b = HttpClient()
assert client_a is client_b  # True，且 __init__ 只执行一次
```

## FastAPI 风格替代方案

无需自定义装饰器，用依赖注入实现「按需单例」，还能在测试中覆盖：

```python
from functools import lru_cache

from fastapi import Depends


class Settings:
    def __init__(self) -> None:
        self.dsn = "postgresql://localhost/app"


@lru_cache
def get_settings() -> Settings:
    return Settings()


@router.get("/ping")
async def ping(settings: Settings = Depends(get_settings)):
    return {"dsn": settings.dsn}
```

## 说明

- 传入不同参数再次调用时**不会**重新初始化，首次调用的参数生效；如需多份配置请用字典/工厂缓存。
- 多进程、多容器部署时每个进程各有一个实例，单例不跨进程共享。
- 只需要一个实例时，模块级变量 `settings = Settings()` 是最简单可靠的写法，且保留类语义。
