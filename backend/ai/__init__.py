"""OfferPilot AI 层公开入口。

用户请求的典型用法：
```python
pipeline = AIPipeline(source=job_market_adapter, model_config=user_config)
outcome = await pipeline.generate_report(profile=..., target_title=..., user_id=...)
```
`model_config` 为空时自动走 L1 预生成或 L3 模板，不会使用服务方统一密钥。
"""

from .config import AISettings
from .model_service import (
    ConnectivityResult,
    ModelConfigError,
    ModelConfigService,
    probe_model_config,
)
from .pipeline import AIPipeline, GenerationOutcome
from .providers import build_chat_model
from .user_config import (
    InMemoryUserModelConfigRepository,
    ModelConfigPublicView,
    UserModelConfig,
)

__all__ = [
    "AIPipeline",
    "AISettings",
    "ConnectivityResult",
    "GenerationOutcome",
    "InMemoryUserModelConfigRepository",
    "ModelConfigError",
    "ModelConfigPublicView",
    "ModelConfigService",
    "UserModelConfig",
    "build_chat_model",
    "probe_model_config",
]
