"""应用入口：创建 `FastAPI` 实例并预留路由注册位置。

在 backend 目录下运行：

    uvicorn app.main:app --reload
"""

from fastapi import FastAPI

app = FastAPI(
    title="Agent-Job-Search API",
    version="0.1.0",
)

# ---------------------------------------------------------------- 路由注册区
# 后续按资源新增 `app/routers/<resource>.py` 后，在此统一挂载：
#
# from app.routers import jobs
# app.include_router(jobs.router, prefix="/api/v1")
# ------------------------------------------------------------- 路由注册区结束
