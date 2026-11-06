"""智能体命令入口。

鉴权：可选。`/help`、`/metric`、`/resources` 访客可用且不调用模型；
`/gaps` 需要登录，未登录返回 401 / 20001。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import success
from app.db.session import get_db
from app.dependencies.auth import get_current_user_optional
from app.models import User
from app.schemas.agent import AgentCommandRequest
from app.services import agent_commands as command_service

router = APIRouter(prefix="/agent", tags=["智能体命令"])


@router.post("/commands", summary="执行命令（/help、/gaps、/metric、/resources）")
async def run_command(
    payload: AgentCommandRequest,
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await command_service.run_command(db, current_user, payload.command)
    )
