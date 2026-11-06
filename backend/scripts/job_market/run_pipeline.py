# -*- coding: utf-8 -*-
"""一键执行采集 -> 标准化 -> 聚合 -> SQLite 入库。

用法：
    python -m backend.scripts.job_market.run_pipeline
    python -m backend.scripts.job_market.run_pipeline --skip-collect
"""
from __future__ import annotations

import argparse

from .aggregate import aggregate_all
from .collect import collect_all
from .common import today_str
from .load_sqlite import load_all
from .normalize import normalize_all
from .sources import SOURCES


def main() -> int:
    parser = argparse.ArgumentParser(description="OfferPilot 岗位市场数据管道")
    parser.add_argument("--date", default=today_str(), help="快照日期 YYYY-MM-DD")
    parser.add_argument("--skip-collect", action="store_true", help="跳过采集，直接用已有快照重建")
    parser.add_argument("--details-limit", type=int, default=None, help="调试用：限制腾讯详情条数")
    args = parser.parse_args()

    if not args.skip_collect:
        outcome = collect_all(args.date, list(SOURCES), args.details_limit)
        if outcome["errors"] and not outcome["results"]:
            print("所有来源采集失败，终止")
            return 1
    else:
        print("[pipeline] 跳过采集，使用已有 raw 快照")

    normalize_all()
    aggregate_all()
    load_all()
    print("[pipeline] 全部完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
