"""一次性真实刷新：GitHub 公开 Search API → 本地快照 → 幂等导入。

与离线导入脚本分开：
- 本脚本会访问 `https://api.github.com/search/repositories`（未认证可调用）；
- `scripts/import_tech_frontier.py` 只读固定 JSON，不访问网络，可离线跑通；
- 抓取结果先写本地缓存，再写快照；数据库只在快照成功后按 repo_id upsert。

GitHub 限流与降级：
- 未认证 Search API 约 10 次/分钟；脚本默认最多 3 页、每页 50 条；
- 成功响应按查询写入 `data/tech_frontier/cache/`，TTL 内不重复请求；
- 网络失败按 1s/2s/4s 指数退避重试 3 次；
- 403/429 读取 `X-RateLimit-Remaining` / `X-RateLimit-Reset` / `Retry-After`，
  等待时间超过 `--max-wait` 则放弃在线刷新；
- 在线失败但有过期缓存时回退缓存，快照标记 `github_cache`；
- 前几页成功、后续页失败时保留已抓取部分，快照标记 `github_partial`；
- 完全失败时不写快照、不写库，返回码 2，并提示改用离线导入脚本。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts\\refresh_tech_frontier.py
    .venv\\Scripts\\python.exe scripts\\refresh_tech_frontier.py \\
        --limit 60 --min-stars 100 --max-pages 2
    .venv\\Scripts\\python.exe scripts\\refresh_tech_frontier.py \\
        --skip-import --source-label github_snapshot \\
        --output data/tech_frontier/stub_repos.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts.tech_frontier.common import (  # noqa: E402
    DEFAULT_CACHE_DIR,
    DEFAULT_SNAPSHOT_FILE,
    iso_cst,
)
from scripts.tech_frontier.github import (  # noqa: E402
    GitHubError,
    GitHubSearchClient,
)
from scripts.tech_frontier.importer import (  # noqa: E402
    dry_run_document,
    import_document,
)


def _json_default(value: object) -> str:
    if isinstance(value, datetime):
        moment = value.replace(tzinfo=UTC) if value.tzinfo is None else value
        return moment.isoformat()
    raise TypeError(f"无法序列化：{type(value).__name__}")


def _write_snapshot(path: Path, snapshot: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2, default=_json_default),
        encoding="utf-8",
    )
    tmp.replace(path)


def _source_label(meta: dict, requested: str) -> str:
    if requested != "auto":
        return requested
    if meta.get("degraded"):
        return "github_cache"
    if meta.get("partial"):
        return "github_partial"
    return "github"


def _json_meta(meta: dict) -> dict:
    """去掉 datetime 对象，保留可直接 JSON 序列化的采集元信息。"""
    return {key: value for key, value in meta.items() if key != "collected_at"}


def build_snapshot(
    rows: list[dict],
    meta: dict,
    *,
    since: date,
    window_days: int,
    source_label: str = "auto",
) -> dict:
    """把采集结果组装成快照文档（脚本与技能 API 共用同一份口径）。"""
    source = _source_label(meta, source_label)
    return {
        "source": source,
        "fetched_at": iso_cst(meta["collected_at"]),
        "window_days": window_days,
        "since": since.isoformat(),
        "query": meta["query"],
        "collection": _json_meta(meta),
        # 条目来源跟随快照级来源，避免固定快照被误标为实时 github
        "items": [{**row, "source": source} for row in rows],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="GitHub 技术前沿一次性真实刷新")
    parser.add_argument("--limit", type=int, default=100, help="最多采集条数（默认 100）")
    parser.add_argument(
        "--min-stars", type=int, default=50, help="最低 star 数（默认 50）"
    )
    parser.add_argument(
        "--per-page", type=int, default=50, help="Search API 每页条数（1–100）"
    )
    parser.add_argument(
        "--max-pages", type=int, default=3, help="最多请求页数（默认 3）"
    )
    parser.add_argument(
        "--window-days", type=int, default=30, help="近期活跃窗口（默认 30 天）"
    )
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        default=None,
        help="活跃起始日期（YYYY-MM-DD），默认今天减 window-days",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE_DIR,
        help="本地缓存目录，默认 data/tech_frontier/cache",
    )
    parser.add_argument(
        "--cache-ttl-seconds", type=int, default=21600, help="缓存 TTL（默认 6 小时）"
    )
    parser.add_argument("--no-cache", action="store_true", help="禁用本地缓存")
    parser.add_argument(
        "--max-wait", type=float, default=90.0, help="限流时最长等待秒数（默认 90）"
    )
    parser.add_argument("--timeout", type=float, default=20.0, help="单次请求超时秒数")
    parser.add_argument("--retries", type=int, default=3, help="网络失败重试次数")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_SNAPSHOT_FILE,
        help="快照输出路径，默认 data/tech_frontier/snapshots/latest.json",
    )
    parser.add_argument(
        "--source-label",
        default="auto",
        help="快照来源标记；auto=根据降级状态自动选择，可显式指定 github_snapshot",
    )
    parser.add_argument("--top-n", type=int, default=10, help="导入摘要聚合 Top N")
    parser.add_argument("--skip-import", action="store_true", help="只写快照，不写数据库")
    parser.add_argument("--dry-run", action="store_true", help="只请求并打印，不写快照/数据库")
    args = parser.parse_args()

    if args.limit < 1:
        print("--limit 必须 ≥ 1")
        return 1
    if args.max_pages < 1:
        print("--max-pages 必须 ≥ 1")
        return 1
    if not 1 <= args.per_page <= 100:
        print("--per-page 必须在 1–100 之间")
        return 1
    if args.window_days < 1:
        print("--window-days 必须 ≥ 1")
        return 1

    since = args.since or (datetime.now(UTC).date() - timedelta(days=args.window_days))
    cache_dir = None if args.no_cache else args.cache_dir
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    try:
        with GitHubSearchClient(
            since=since,
            min_stars=args.min_stars,
            per_page=args.per_page,
            cache_dir=cache_dir,
            cache_ttl_seconds=args.cache_ttl_seconds,
            token=token,
            timeout_seconds=args.timeout,
            max_retries=args.retries,
            max_wait_seconds=args.max_wait,
        ) as client:
            rows, meta = client.fetch(limit=args.limit, max_pages=args.max_pages)
    except GitHubError as exc:
        print(
            json.dumps(
                {
                    "status": "failed",
                    "reason": str(exc),
                    "hint": (
                        "GitHub API 不可用；已保留数据库原状。"
                        "可运行 scripts/import_tech_frontier.py 使用离线固定快照。"
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2

    if not rows:
        print(
            json.dumps(
                {
                    "status": "empty",
                    "reason": "GitHub 返回 0 条符合条件的仓库，未覆盖已有快照/数据",
                    "meta": _json_meta(meta),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1

    source = _source_label(meta, args.source_label)
    snapshot = build_snapshot(
        rows,
        meta,
        since=since,
        window_days=args.window_days,
        source_label=args.source_label,
    )

    if args.dry_run:
        summary = dry_run_document(
            snapshot, limit=args.limit, top_n=args.top_n, window_days=args.window_days
        )
        print(
            json.dumps(
                {"status": "dry-run", "meta": _json_meta(meta), "preview": summary},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    _write_snapshot(args.output, snapshot)
    result = {
        "status": "ok",
        "snapshot": str(args.output),
        "source": source,
        "meta": _json_meta(meta),
    }

    if args.skip_import:
        result["import"] = "skipped"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    try:
        from app.db.session import SessionLocal

        async def _import():
            async with SessionLocal() as session:
                return await import_document(
                    session,
                    snapshot,
                    limit=args.limit,
                    top_n=args.top_n,
                    window_days=args.window_days,
                )

        result["import"] = asyncio.run(_import())
    except Exception as exc:  # noqa: BLE001  运维脚本需要把失败原因原样输出给操作者
        result["status"] = "import_failed"
        result["reason"] = f"{type(exc).__name__}: {exc}"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
