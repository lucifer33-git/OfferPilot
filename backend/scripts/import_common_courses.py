"""导入公共课学习资源（英语语法 / 高等数学 / 线性代数 / 概率论与数理统计）。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts\\import_common_courses.py
    .venv\\Scripts\\python.exe scripts\\import_common_courses.py --refresh

口径：
- 只处理 index.json 中属于四个公共课分类的资源，不触碰计算机类与金融/财会类；
- 默认只插入不存在的 slug，已有资源（含后台编辑过的）一律跳过；
- `--refresh` 才按文件内容更新已有公共课资源；
- 输出按方向的 inserted / updated / skipped 分布，便于核对批次。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import defaultdict
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import SessionLocal  # noqa: E402
from app.learning import importer  # noqa: E402
from app.models import (  # noqa: E402
    CATEGORY_ENGLISH_GRAMMAR,
    CATEGORY_MATH_CALCULUS,
    CATEGORY_MATH_LINEAR_ALGEBRA,
    CATEGORY_MATH_PROB_STATS,
)

COMMON_CATEGORIES = (
    CATEGORY_ENGLISH_GRAMMAR,
    CATEGORY_MATH_CALCULUS,
    CATEGORY_MATH_LINEAR_ALGEBRA,
    CATEGORY_MATH_PROB_STATS,
)


def _empty_counter() -> dict[str, int]:
    return {"inserted": 0, "updated": 0, "skipped": 0}


async def run(path: Path, *, refresh: bool) -> dict:
    documents, failures = importer.load_index(path)
    selected = [doc for doc in documents if doc.category in COMMON_CATEGORIES]

    async with SessionLocal() as session:
        summary = await importer.upsert_documents(
            session, selected, refresh=refresh
        )

    result_by_slug = {item["slug"]: item["result"] for item in summary["items"]}
    by_category: dict[str, dict[str, int]] = defaultdict(_empty_counter)
    for document in selected:
        result = result_by_slug.get(document.slug, "")
        counter = by_category[document.category]
        if result == "inserted":
            counter["inserted"] += 1
        elif result == "updated":
            counter["updated"] += 1
        else:
            counter["skipped"] += 1

    return {
        "inserted": summary["inserted"],
        "updated": summary["updated"],
        "skipped": summary["skipped"],
        "by_category": dict(by_category),
        "failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="导入公共课学习资源（幂等）")
    parser.add_argument(
        "--index",
        type=Path,
        default=BACKEND_ROOT / "data" / "learning" / "index.json",
        help="index.json 路径",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="按文件内容更新已存在的公共课资源（默认跳过）",
    )
    args = parser.parse_args()

    if not args.index.exists():
        print(f"路径不存在：{args.index}")
        return 1

    summary = asyncio.run(run(args.index, refresh=args.refresh))
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if summary["failures"] and not (
        summary["inserted"] or summary["updated"] or summary["skipped"]
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
