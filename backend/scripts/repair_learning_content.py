"""学习内容存量治理：清理旧版“阶段 + 时长”正文并回填知识点。

用法（在 backend 目录执行）：

    # 只审计，不改库；有残留时退出码为 1
    .venv\\Scripts\\python.exe scripts\\repair_learning_content.py --check

    # 按 data/learning 重新导入正文，并回填旧任务的知识点
    .venv\\Scripts\\python.exe scripts\\repair_learning_content.py --apply

判定口径：
- 资源正文不含“阶段 N / X 小时 / 第 N 周 / 学完大约”；
- 不存在“正文仍是阶段 + 时长结构且 key_points 为空”的学习任务。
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
from app.learning.repair import (  # noqa: E402
    audit_learning_content,
    repair_learning_content,
)


async def run(directory: Path, *, apply: bool) -> dict:
    documents: list = []
    skipped: list[dict[str, str]] = []
    if apply:
        documents, skipped = importer.load_directory(directory)

    async with SessionLocal() as session:
        if apply:
            imported = await importer.upsert_documents(
                session, documents, refresh=True
            )
            repaired = await repair_learning_content(session)
            return {
                "mode": "apply",
                "import": imported,
                "repair": repaired,
                "skipped": skipped,
            }
        audit = await audit_learning_content(session)
        return {"mode": "check", "audit": audit.as_dict()}


def main() -> int:
    parser = argparse.ArgumentParser(description="学习内容存量治理（阶段/时长清理）")
    parser.add_argument(
        "--dir",
        type=Path,
        default=BACKEND_ROOT / "data" / "learning",
        help="学习资源 markdown 目录",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="只审计不改库（默认行为，显式写出便于流水线调用）",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="执行导入与回填；默认只审计",
    )
    args = parser.parse_args()

    result = asyncio.run(run(args.dir, apply=args.apply))
    print(json.dumps(result, ensure_ascii=False, indent=2))

    audit = result.get("repair", {}).get("audit") or result.get("audit") or {}
    return 0 if audit.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
