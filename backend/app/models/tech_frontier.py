"""技术前沿动态：GitHub 公开仓库快照。

数据由离线导入脚本 `scripts/import_tech_frontier.py` 或一次性真实刷新脚本
`scripts/refresh_tech_frontier.py` 写入，应用只读。

口径：
- 唯一键为 GitHub 仓库数字 id（`repo_id`），重复导入只更新不新增；
- 只保存仓库级公开元数据，不保存 owner 的联系方式、贡献者等个人信息；
- `repo_created_at` 是 GitHub 仓库创建时间，用于「近 30 天新增仓库数」聚合；
- 时间统一按 UTC naive DATETIME 存储，与项目其他表一致。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class TechFrontierRepo(TimestampMixin, Base):
    __tablename__ = "tech_frontier_repos"
    __table_args__ = (
        UniqueConstraint("repo_id", name="uq_tech_frontier_repo_id"),
        Index("ix_tech_frontier_language", "primary_language"),
        Index("ix_tech_frontier_stars", "stars"),
        Index("ix_tech_frontier_pushed_at", "pushed_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    # GitHub 仓库数字 id：跨改名/转移唯一，作为幂等导入键
    repo_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    owner: Mapped[str] = mapped_column(String(100), nullable=False)
    # 主语言可能为空（GitHub 无法识别），接口返回 null，不臆造
    primary_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stars: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # topic 是仓库维护者填写的公开标签，可能为空数组
    topics: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    # 简介可能为空，接口返回 null，不用占位文案伪造
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    repo_created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    pushed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # 该条快照的采集时间；接口用 max(collected_at) 作为刷新时间
    collected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    # 数据来源：github（实时刷新）/ github_snapshot（固定快照）/ stub（离线桩）
    source: Mapped[str] = mapped_column(String(32), default="github", nullable=False)


__all__ = ["TechFrontierRepo"]
