"""简历模板列表（公开只读）：前端「选模板」步骤取值处。"""

from __future__ import annotations

from fastapi import APIRouter

from app.core.errors import success
from app.services import resume_templates

router = APIRouter(prefix="/resume-templates", tags=["简历"])


@router.get("", summary="简历模板列表（访客可读）")
async def list_resume_templates():
    return success({"templates": resume_templates.serialize_all()})
