"""智能体命令请求模型。

命令解析全部在后端完成，前端只需把输入框原文提交上来；
命令入口不依赖模型配置，`/help` 在未配置 BYOK 时也返回静态说明与本地知识库结果。
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import StrictModel


class AgentCommandRequest(StrictModel):
    command: str = Field(
        min_length=1,
        max_length=500,
        description="命令原文，如 `/help`、`/metric 薪资`、`/resources SQL`",
    )
