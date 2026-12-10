"""技能 API 请求模型：简历生成、诊断报告、岗位前沿抓取。"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import StrictModel


class JobFrontierRefreshRequest(StrictModel):
    """自动化抓取岗位前沿的入参。

    - `include_jobs`：抓取公开校招岗位（腾讯 / 京东）并导入 `jobs` 表；
    - `include_tech_frontier`：抓取 GitHub 近窗活跃仓库并导入 `tech_frontier_repos`；
    - 两者至少开启一项，否则请求没有实际动作。
    """

    include_jobs: bool = True
    include_tech_frontier: bool = True
    # 留空表示全部来源；只接受 scripts/job_market/sources.py 中登记的来源 id
    job_sources: list[str] = Field(default_factory=list, max_length=10)
    details_limit: int | None = Field(default=None, ge=1, le=500)
    tech_limit: int = Field(default=100, ge=1, le=500)
    min_stars: int = Field(default=50, ge=0, le=1_000_000)
    max_pages: int = Field(default=3, ge=1, le=10)
    window_days: int = Field(default=30, ge=1, le=365)
