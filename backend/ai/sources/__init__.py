"""数据来源适配层。"""

from .job_market import (
    InMemoryJobMarketSource,
    JobMarketSource,
    JobMarketStats,
    JobRequirement,
)

__all__ = [
    "InMemoryJobMarketSource",
    "JobMarketSource",
    "JobMarketStats",
    "JobRequirement",
]
