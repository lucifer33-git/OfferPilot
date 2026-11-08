"""给指定学号授予 / 回收管理员角色（不写死任何账号）。

用法（在 backend 目录执行）：

    .venv\\Scripts\\python.exe scripts/grant_admin.py --student-id 2025111191
    .venv\\Scripts\\python.exe scripts/grant_admin.py --student-id 2025111191 --revoke

也可用环境变量 `ADMIN_BOOTSTRAP_STUDENT_IDS`（逗号分隔）：启动时对已注册账号提升，
注册成功时再次命中即生效；账号尚未注册不会导致启动失败。
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import User, UserRole  # noqa: E402


async def run(student_id: str, *, revoke: bool) -> dict:
    role = UserRole.USER if revoke else UserRole.SUPER_ADMIN
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.student_id == student_id))
        if user is None:
            return {
                "student_id": student_id,
                "updated": False,
                "reason": "账号尚未注册；可改用 ADMIN_BOOTSTRAP_STUDENT_IDS，注册后自动生效",
            }
        user.role = role
        await session.commit()
        return {"student_id": student_id, "updated": True, "role": role}


def main() -> int:
    parser = argparse.ArgumentParser(description="授予/回收管理员角色")
    parser.add_argument("--student-id", required=True, help="10 位学号")
    parser.add_argument("--revoke", action="store_true", help="回收为普通用户")
    args = parser.parse_args()

    result = asyncio.run(run(args.student_id.strip(), revoke=args.revoke))
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
