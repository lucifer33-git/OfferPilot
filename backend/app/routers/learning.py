"""学习资源接口：公开只读、当前计划推荐、URL 参考导入、管理员运营。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ApiError, success
from app.core.rate_limit import learning_request_user_limiter
from app.db.session import get_db
from app.dependencies.auth import get_current_user, require_admin
from app.models import (
    DEMAND_DIRECTION_STATUSES,
    DEMAND_REQUEST_STATUSES,
    JOB_PROFILE_STATUSES,
    LEARNING_CATEGORIES,
    LEARNING_DIFFICULTIES,
    LEARNING_STATUSES,
    User,
)
from app.schemas.learning import (
    JobSkillProfileUpdate,
    LearningResourceCreate,
    LearningResourceUpdate,
    ReferenceImportRequest,
    ResourceRequestCreate,
)
from app.services import job_profiles as job_profile_service
from app.services import learning as learning_service

router = APIRouter(prefix="/learning", tags=["学习资源"])


def _validate_category(category: str | None) -> None:
    if category and category not in LEARNING_CATEGORIES:
        raise ApiError(70012, f"分类非法，仅允许：{', '.join(LEARNING_CATEGORIES)}")


@router.get("/resources", summary="学习资源列表（仅已发布）")
async def list_resources(
    category: str | None = Query(
        None,
        max_length=24,
        description="COMPUTER / FINANCE_ACCOUNTING / ENGLISH_GRAMMAR / MATH_CALCULUS / "
        "MATH_LINEAR_ALGEBRA / MATH_PROB_STATS",
    ),
    tag: list[str] | None = Query(None, description="标签，可重复"),
    audience: str | None = Query(None, max_length=32, description="受众，如 实习 / 应届"),
    difficulty: str | None = Query(
        None, max_length=16, description="BEGINNER / INTERMEDIATE / ADVANCED"
    ),
    q: str | None = Query(None, max_length=64, description="关键词（标题/摘要/标签）"),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    _validate_category(category)
    if difficulty and difficulty not in LEARNING_DIFFICULTIES:
        raise ApiError(70012, f"难度非法，仅允许：{', '.join(LEARNING_DIFFICULTIES)}")
    return success(
        await learning_service.list_resources(
            db,
            category=category,
            tags=tag,
            audience=audience,
            difficulty=difficulty,
            q=q,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/recommendations", summary="按当前学习计划推荐资源")
async def recommend_resources(
    plan_id: str | None = Query(None, description="指定学习计划；缺省取最近 ACTIVE 计划"),
    limit: int = Query(10, ge=1, le=30),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await learning_service.recommendations(
            db, current_user, plan_id=plan_id, limit=limit
        )
    )


@router.get("/resources/{resource_id}", summary="学习资源详情（含 markdown 正文）")
async def get_resource(resource_id: str, db: AsyncSession = Depends(get_db)):
    resource = await learning_service.get_resource(db, resource_id, public_only=True)
    return success(learning_service.resource_payload(resource, include_body=True))


@router.post(
    "/references",
    status_code=201,
    summary="导入参考链接（管理员；清洗后存为待整理草稿）",
)
async def import_reference(
    payload: ReferenceImportRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """服务端会外发抓取任意 URL，必须管理员专属，不能只靠前端隐藏入口。"""
    data = await learning_service.import_reference(
        db, payload.url, actor=admin
    )
    return success(data, message="created", status_code=201)


@router.post("/resource-requests", summary="提交资料需求反馈（登录用户）")
async def create_resource_request(
    payload: ResourceRequestCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    retry_after = learning_request_user_limiter.check(
        f"user:{current_user.id}",
        limit=settings.learning_request_user_limit_per_hour,
        window_seconds=3600,
    )
    if retry_after is not None:
        raise ApiError(10004, headers={"Retry-After": str(retry_after)})
    data = await job_profile_service.create_resource_request(
        db, current_user, payload
    )
    return success(
        data,
        message="created" if data["created"] else "ok",
        status_code=201 if data["created"] else 200,
    )


# ------------------------------------------------------------------ 管理端
@router.get("/admin/job-profiles", summary="岗位-技能映射列表（管理员）")
async def admin_list_job_profiles(
    status: str | None = Query(None, max_length=16, description="ACTIVE / DISABLED"),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if status and status not in JOB_PROFILE_STATUSES:
        raise ApiError(70012, f"状态非法，仅允许：{', '.join(JOB_PROFILE_STATUSES)}")
    return success(await job_profile_service.list_profiles(db, status=status))


@router.patch("/admin/job-profiles/{role_key}", summary="维护岗位-技能映射（管理员）")
async def admin_update_job_profile(
    role_key: str,
    payload: JobSkillProfileUpdate,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await job_profile_service.update_profile(db, role_key, payload)
    )


@router.get("/admin/demand-feedback", summary="学习方向缺口反馈（管理员）")
async def admin_list_demand_feedback(
    role_key: str | None = Query(None, max_length=32),
    direction_status: str | None = Query(None, max_length=16),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if direction_status and direction_status not in DEMAND_DIRECTION_STATUSES:
        raise ApiError(
            70012,
            f"方向状态非法，仅允许：{', '.join(DEMAND_DIRECTION_STATUSES)}",
        )
    return success(
        await job_profile_service.list_feedback(
            db,
            role_key=role_key,
            direction_status=direction_status,
            page=page,
            page_size=page_size,
        )
    )


@router.get(
    "/admin/resource-requests",
    summary="资料需求反馈列表（管理员，按岗位聚合）",
)
async def admin_list_resource_requests(
    status: str | None = Query(None, max_length=16, description="PENDING / RESOLVED / IGNORED"),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if status and status not in DEMAND_REQUEST_STATUSES:
        raise ApiError(
            70012,
            f"状态非法，仅允许：{', '.join(DEMAND_REQUEST_STATUSES)}",
        )
    return success(
        await job_profile_service.list_resource_requests(
            db, status=status, page=page, page_size=page_size
        )
    )


@router.get("/admin/resources", summary="资源列表（管理员，含草稿/归档）")
async def admin_list_resources(
    status: str | None = Query(None, description="DRAFT / PUBLISHED / ARCHIVED"),
    category: str | None = Query(None, max_length=24),
    q: str | None = Query(None, max_length=64),
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    _validate_category(category)
    if status and status not in LEARNING_STATUSES:
        raise ApiError(70012, f"状态非法，仅允许：{', '.join(LEARNING_STATUSES)}")
    return success(
        await learning_service.list_resources(
            db,
            category=category,
            tags=None,
            audience=None,
            difficulty=None,
            q=q,
            page=page,
            page_size=page_size,
            include_all_statuses=True,
            status=status,
        )
    )


@router.post("/admin/resources", status_code=201, summary="新增资源（管理员）")
async def admin_create_resource(
    payload: LearningResourceCreate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    data = await learning_service.create_resource(db, payload, actor=admin)
    return success(data, message="created", status_code=201)


@router.get(
    "/admin/resources/{resource_id}", summary="资源详情（管理员，含草稿/归档正文）"
)
async def admin_get_resource(
    resource_id: str,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    resource = await learning_service.get_resource(db, resource_id, public_only=False)
    return success(learning_service.resource_payload(resource, include_body=True))


@router.post("/admin/resources/import", summary="批量导入 markdown（管理员，读取 front-matter）")
async def admin_import_markdown(
    files: list[UploadFile] = File(..., description="一个或多个 .md 文件"),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    contents: list[tuple[str, str]] = []
    failures: list[dict[str, str]] = []
    for file in files:
        raw = await file.read()
        if len(raw) > 1_000_000:
            failures.append({"file": file.filename or "unknown", "reason": "文件超过 1MB"})
            continue
        try:
            contents.append((file.filename or "untitled.md", raw.decode("utf-8")))
        except UnicodeDecodeError:
            failures.append(
                {
                    "file": file.filename or "unknown",
                    "reason": "文件必须为 UTF-8 编码的 markdown",
                }
            )
    result = await learning_service.import_markdown_files(db, contents, actor=admin)
    result["failures"] = failures + result.get("failures", [])
    return success(result, message="imported")


@router.patch("/admin/resources/{resource_id}", summary="编辑 / 发布 / 归档 / 调权重")
async def admin_update_resource(
    resource_id: str,
    payload: LearningResourceUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    data = await learning_service.update_resource(
        db, resource_id, payload, actor=admin
    )
    return success(data)


@router.get("/admin/resources/{resource_id}/audits", summary="资源变更审计")
async def admin_list_audits(
    resource_id: str,
    page: int = Query(1, ge=1, le=100000),
    page_size: int = Query(20, ge=1, le=50),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return success(
        await learning_service.list_audits(
            db, resource_id, page=page, page_size=page_size
        )
    )
