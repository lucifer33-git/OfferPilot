"""管理端审核请求模型。

处置动作语义：
- `APPROVE`：待审核 → 已发布；
- `REJECT`：待审核 → 终态（驳回，作者可看到理由）；
- `HIDE`：已发布 → 终态（下架，作者可看到理由）。
驳回与下架必须填写理由，理由会展示给作者并写入处置留痕。
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import StrictModel

ModerationActionLiteral = Literal["APPROVE", "REJECT", "HIDE"]


class ModerationReviewRequest(StrictModel):
    action: ModerationActionLiteral
    reason: str | None = Field(default=None, max_length=200, description="处置理由")

    @model_validator(mode="after")
    def _reason_required_for_removal(self) -> ModerationReviewRequest:
        if self.action in ("REJECT", "HIDE"):
            text = (self.reason or "").strip()
            if not text:
                raise ValueError("驳回或下架必须填写理由")
            self.reason = text
        elif self.reason is not None:
            self.reason = self.reason.strip() or None
        return self
