"""离线导入技术前沿固定快照到 `tech_frontier_repos`（可重复执行、可限制条数）。

这个脚本**不访问网络**，适合演示环境、CI 和 GitHub API 不可达时使用。
固定快照默认读取 `data/tech_frontier/stub_repos.json`；也可以用真实刷新脚本产出的
任意 JSON 快照（结构一致）。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts\\import_tech_frontier.py
    .venv\\Scripts\\python.exe scripts\\import_tech_frontier.py --limit 20 --dry-run
    .venv\\Scripts\\python.exe scripts\\import_tech_frontier.py \\
        --file data/tech_frontier/stub_repos.json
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

from scripts.tech_frontier.common import DEFAULT_STUB_FILE, load_json_file  # noqa: E402
from scripts.tech_frontier.importer import (  # noqa: E402
    dry_run_document,
    import_document,
)


async def run(path: Path, *, limit: int, top_n: int, window_days: int, dry_run: bool):
    document = load_json_file(path)
    if dry_run:
        return dry_run_document(
            document, limit=limit, top_n=top_n, window_days=window_days
        )

    from app.db.session import SessionLocal

    async with SessionLocal() as session:
        return await import_document(
            session, document, limit=limit, top_n=top_n, window_days=window_days
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="离线导入技术前沿固定快照")
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_STUB_FILE,
        help="固定快照 JSON 路径，默认 data/tech_frontier/stub_repos.json",
    )
    parser.add_argument(
        "--limit", type=int, default=100, help="最多导入条数（默认 100）"
    )
    parser.add_argument(
        "--top-n", type=int, default=10, help="聚合 Top N（默认 10）"
    )
    parser.add_argument(
        "--window-days", type=int, default=30, help="新增仓库统计窗口（默认 30 天）"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="只校验与聚合，不写数据库"
    )
    args = parser.parse_args()

    if args.limit < 1:
        print("--limit 必须 ≥ 1")
        return 1
    if not 1 <= args.top_n <= 50:
        print("--top-n 必须在 1–50 之间")
        return 1
    if args.window_days < 1:
        print("--window-days 必须 ≥ 1")
        return 1
    if not args.file.is_file():
        print(f"文件不存在：{args.file}")
        return 1

    summary = asyncio.run(
        run(
            args.file,
            limit=args.limit,
            top_n=args.top_n,
            window_days=args.window_days,
            dry_run=args.dry_run,
        )
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
