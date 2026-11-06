"""无密钥/不联网演示：`python -m ai.demo`（在 backend 目录执行）。

演示两层：
- L1：读取 `precomputed/` 中的样例，零成本零延迟；
- L3：强制禁用预生成与在线模型，展示模板兜底。
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace

from .config import DEFAULT_PRECOMPUTED_DIR, AISettings
from .demo_data import (
    DEMO_PROFILE,
    DEMO_REQUIREMENTS,
    DEMO_RESOURCES,
    DEMO_STATS,
    build_demo_source,
)
from .pipeline import AIPipeline


def _offline_settings() -> AISettings:
    base = AISettings.from_env()
    return replace(
        base,
        provider="none",
        precomputed_enabled=False,
        cache_ttl_seconds=0,
    )


async def main() -> None:
    source = build_demo_source()
    settings = AISettings.from_env()

    l1 = AIPipeline(
        source=source,
        settings=replace(
            settings,
            precomputed_enabled=True,
            precomputed_dir=str(DEFAULT_PRECOMPUTED_DIR),
        ),
    )
    l3 = AIPipeline(source=source, settings=_offline_settings())

    report_l1 = await l1.generate_report(
        profile=DEMO_PROFILE,
        target_title=DEMO_STATS.job_title,
        city="上海",
        case_id="demo-report",
        user_id="demo-user",
    )
    learning_l1 = await l1.generate_learning_plan(
        profile=DEMO_PROFILE,
        target_title=DEMO_STATS.job_title,
        weeks=8,
        resources=DEMO_RESOURCES,
        case_id="demo-learning",
        user_id="demo-user",
    )
    report_l3 = await l3.generate_report(
        profile=DEMO_PROFILE,
        target_title=DEMO_STATS.job_title,
        city="上海",
        user_id="demo-user",
    )
    learning_l3 = await l3.generate_learning_plan(
        profile=DEMO_PROFILE,
        target_title=DEMO_STATS.job_title,
        weeks=8,
        resources=DEMO_RESOURCES,
        user_id="demo-user",
    )

    print("== L1 预生成（比赛/离线模式）==")
    print(json.dumps(report_l1.to_public_dict(), ensure_ascii=False, indent=2))
    print(json.dumps(learning_l1.to_public_dict(), ensure_ascii=False, indent=2))
    print("== L3 模板兜底（无任何密钥）==")
    print(json.dumps(report_l3.to_public_dict(), ensure_ascii=False, indent=2))
    print(json.dumps(learning_l3.to_public_dict(), ensure_ascii=False, indent=2))
    print("== 输入数据摘要 ==")
    print(
        json.dumps(
            {
                "market_sample_size": DEMO_STATS.sample_size,
                "requirements": len(DEMO_REQUIREMENTS),
                "resources": len(DEMO_RESOURCES),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
