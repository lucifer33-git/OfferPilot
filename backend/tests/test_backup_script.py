"""备份脚本：SQLite 一致性快照 + storage 打包（全离线）。"""

from __future__ import annotations

import json
import sqlite3
import zipfile
from pathlib import Path

from scripts import backup_db


def _make_db(path: Path) -> None:
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE demo (id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO demo (name) VALUES ('offerpilot')")
        conn.commit()


def test_backup_packages_db_and_storage(tmp_path):
    db_path = tmp_path / "app.db"
    _make_db(db_path)

    storage = tmp_path / "storage"
    (storage / "resumes" / "task-1").mkdir(parents=True)
    (storage / "resumes" / "task-1" / "resume.pdf").write_bytes(b"%PDF-1.4")
    (storage / "reports" / "r-1").mkdir(parents=True)
    (storage / "reports" / "r-1" / "report.pdf").write_bytes(b"%PDF-1.4")

    archive = backup_db.build_backup(
        db_path=db_path, storage_dir=storage, output_dir=tmp_path / "backups"
    )

    assert archive.name.startswith("offerpilot-backup-")
    assert archive.suffix == ".zip"
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        assert "app.db" in names
        assert "storage/resumes/task-1/resume.pdf" in names
        assert "storage/reports/r-1/report.pdf" in names
        manifest = json.loads(bundle.read("manifest.json"))
    assert manifest["storage_exists"] is True
    assert "app.db" in manifest["files"]

    # 快照应是可读 SQLite 库，且数据完整
    with zipfile.ZipFile(archive) as bundle:
        extracted = tmp_path / "extracted.db"
        extracted.write_bytes(bundle.read("app.db"))
    with sqlite3.connect(extracted) as conn:
        rows = conn.execute("SELECT name FROM demo").fetchall()
    assert rows == [("offerpilot",)]


def test_backup_missing_db_is_readable(tmp_path, capsys):
    code = backup_db.main(
        [
            "--db",
            str(tmp_path / "missing.db"),
            "--storage",
            str(tmp_path / "storage"),
            "--output",
            str(tmp_path / "backups"),
        ]
    )
    assert code == 2
    assert "数据库文件不存在" in capsys.readouterr().err
