"""导入学习资源种子（index.json / markdown front-matter），按 slug 幂等。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts\\import_learning_resources.py
    .venv\\Scripts\\python.exe scripts\\import_learning_resources.py --refresh
    .venv\\Scripts\\python.exe scripts\\import_learning_resources.py --dir data/learning

口径：
- `data/learning/` 仅作首次种子；默认只插入不存在的资源，不覆盖后台编辑；
- `--refresh` 才按文件内容更新已有资源；
- 单个文件失败会打印可读 skip 原因并继续；全部失败返回非 0。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import SessionLocal  # noqa: E402
from app.learning import importer  # noqa: E402


async def run(path: Path, *, use_dir: bool, refresh: bool) -> dict:
    if use_dir:
        documents, skipped = importer.load_directory(path)
    else:
        documents, skipped = importer.load_index(path)
    async with SessionLocal() as session:
        summary = await importer.upsert_documents(
            session, documents, refresh=refresh
        )
    summary["failures"] = skipped
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="导入学习资源 seed（幂等）")
    parser.add_argument(
        "--index",
        type=Path,
        default=BACKEND_ROOT / "data" / "learning" / "index.json",
        help="index.json 路径",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=None,
        help="直接扫描目录下的 .md（读取 front-matter）",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="按文件内容更新已存在的资源（默认跳过，以库为准）",
    )
    args = parser.parse_args()

    source = args.dir or args.index
    if not source.exists():
        print(f"路径不存在：{source}")
        return 1

    summary = asyncio.run(run(source, use_dir=bool(args.dir), refresh=args.refresh))
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["failures"] and not (
        summary["inserted"] or summary["updated"] or summary["skipped"]
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
