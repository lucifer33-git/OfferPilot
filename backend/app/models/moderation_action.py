"""人工审核处置留痕：谁在什么时候对哪条内容做了什么、理由、状态变化。

设计口径：
- 审核结论由 `moderation_records` 记录，处置动作单独落本表，两者可按
  `content_type + content_id` 串联查询；
- 学校快照直接冗余在表上，SCHOOL_ADMIN 只能看本校留痕，无需再回表关联；
- 操作人与作者都允许置空（账号删除后留痕必须保留），便于审计追溯。
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

# 处置动作：通过 / 驳回（待审转终态）/ 下架（已发布转终态）
MODERATION_ACTIONS = ("APPROVE", "REJECT", "HIDE")


class ModerationAction(TimestampMixin, Base):
    __tablename__ = "moderation_actions"
    __table_args__ = (
        Index("ix_moderation_actions_content", "content_type", "content_id", "created_at"),
        Index("ix_moderation_actions_actor_created", "actor_id", "created_at"),
        Index("ix_moderation_actions_school_created", "school_code", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # POST / COMMENT
    content_type: Mapped[str] = mapped_column(String(16), nullable=False)
    content_id: Mapped[str] = mapped_column(String(36), nullable=False)
    # 执行处置的管理员；账号删除后置空，留痕本身保留
    actor_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # 内容作者；用于学校维度审计与申诉定位
    author_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    school_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    old_status: Mapped[str] = mapped_column(String(16), nullable=False)
    new_status: Mapped[str] = mapped_column(String(16), nullable=False)
    # 驳回 / 下架时必填，作为对作者的说明；通过时可为空
    reason: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    source_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)


__all__ = ["MODERATION_ACTIONS", "ModerationAction"]
