"""用户模型。"""

from __future__ import annotations

import uuid

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class UserStatus:
    """账号生命周期状态（`users.account_status`）。"""

    ACTIVE = "ACTIVE"
    DISABLED = "DISABLED"
    DEACTIVATED = "DEACTIVATED"


class UserRole:
    """账号权限角色（`users.status`）：普通用户 / 管理员。"""

    USER = "USER"
    ADMIN = "ADMIN"


class EntitlementType:
    """额度类型：只做简单计数，不做积分流水 / 充值 / 套餐（MVP 口径）。"""

    STANDARD = "STANDARD"
    SUFE_FREE = "SUFE_FREE"
    UNLIMITED = "UNLIMITED"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    phone: Mapped[str | None] = mapped_column(
        String(11), unique=True, index=True, nullable=True
    )
    # 学号直注通道（公测）：可空，手机号注册用户没有；唯一索引防重复注册
    student_id: Mapped[str | None] = mapped_column(
        String(32), unique=True, index=True, nullable=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    nickname: Mapped[str] = mapped_column(String(20), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # 账号生命周期：ACTIVE / DISABLED / DEACTIVATED（语义不变）
    status: Mapped[str] = mapped_column(
        String(16), default=UserStatus.ACTIVE, index=True, nullable=False
    )
    # 权限角色：USER / ADMIN；后台资源管理等接口按此校验
    role: Mapped[str] = mapped_column(
        String(16), default=UserRole.USER, index=True, nullable=False
    )
    # 上财学生第一批用户，享有免费额度；演示账号为 UNLIMITED
    entitlement_type: Mapped[str] = mapped_column(
        String(16), default=EntitlementType.STANDARD, nullable=False
    )
    # 剩余次数；NULL 表示不限。扣减必须是原子 UPDATE，禁止读-改-写
    quota_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
