"""公测备份：把 SQLite 数据库与 storage 产物打包成带时间戳的 zip。

用法（在 backend 目录）：

    .venv/Scripts/python.exe scripts/backup_db.py
    .venv/Scripts/python.exe scripts/backup_db.py --output D:/backups
    .venv/Scripts/python.exe scripts/backup_db.py --db app.db --storage storage

要点：
- 数据库使用 SQLite 官方 backup API 生成一致性快照（WAL 中的增量也会包含），
  直接复制 app.db 在 WAL 模式下可能丢最近写入；
- 存储目录不存在时只告警，不阻断数据库备份；
- 失败输出可读原因并以非 0 退出，便于定时任务告警。
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = BACKEND_ROOT / "app.db"
DEFAULT_STORAGE = BACKEND_ROOT / "storage"
DEFAULT_OUTPUT = BACKEND_ROOT / "backups"


def _resolve(value: str, default: Path) -> Path:
    path = Path(value) if value else default
    if not path.is_absolute():
        path = BACKEND_ROOT / path
    return path


def _snapshot_sqlite(source: Path, target: Path) -> None:
    """用 backup API 复制，保证快照一致（含 WAL 中尚未合并的写入）。"""
    source_uri = f"file:{source.as_posix()}?mode=ro"
    src = sqlite3.connect(source_uri, uri=True, timeout=30)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        # sqlite3 的 with 只提交事务，不关闭连接；Windows 下不显式关闭会锁住快照文件
        dst.close()
        src.close()


def build_backup(*, db_path: Path, storage_dir: Path, output_dir: Path) -> Path:
    if not db_path.is_file():
        raise FileNotFoundError(f"数据库文件不存在：{db_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    archive_path = output_dir / f"offerpilot-backup-{stamp}.zip"

    with tempfile.TemporaryDirectory(prefix="offerpilot-backup-") as temp:
        snapshot = Path(temp) / "app.db"
        _snapshot_sqlite(db_path, snapshot)

        manifest: dict[str, object] = {
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "database_source": str(db_path),
            "database_snapshot_bytes": snapshot.stat().st_size,
            "storage_dir": str(storage_dir),
            "storage_exists": storage_dir.is_dir(),
            "files": [],
        }

        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot, arcname="app.db")
            manifest["files"].append("app.db")

            if storage_dir.is_dir():
                for item in sorted(storage_dir.rglob("*")):
                    if not item.is_file():
                        continue
                    relative = item.relative_to(storage_dir).as_posix()
                    archive.write(item, arcname=f"storage/{relative}")
                    manifest["files"].append(f"storage/{relative}")
            else:
                manifest["warning"] = f"存储目录不存在，已跳过：{storage_dir}"

            archive.writestr(
                "manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
            )

    return archive_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="备份 app.db 与 storage 目录")
    parser.add_argument("--db", default="", help="SQLite 数据库路径，默认 backend/app.db")
    parser.add_argument("--storage", default="", help="产物目录，默认 backend/storage")
    parser.add_argument("--output", default="", help="备份输出目录，默认 backend/backups")
    args = parser.parse_args(argv)

    db_path = _resolve(args.db, DEFAULT_DB)
    storage_dir = _resolve(args.storage, DEFAULT_STORAGE)
    output_dir = _resolve(args.output, DEFAULT_OUTPUT)

    try:
        archive = build_backup(db_path=db_path, storage_dir=storage_dir, output_dir=output_dir)
    except FileNotFoundError as exc:
        print(f"[backup] 失败：{exc}", file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error) as exc:
        print(f"[backup] 失败：{exc}", file=sys.stderr)
        return 1

    print(f"[backup] 完成：{archive}（{archive.stat().st_size} bytes）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
