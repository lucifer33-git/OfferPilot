---
id: python-fastapi
title: Python 服务端实战：FastAPI 接口与数据层
category: 计算机类
tags:
  - Python
  - FastAPI
  - Pydantic
  - SQLAlchemy
  - REST
  - 后端开发
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 90
status: PUBLISHED
sort_weight: 110
---

# Python 服务端实战：FastAPI 接口与数据层

## 这篇解决什么问题

数据分析背景转后端，常见短板是“脚本能跑，但服务不能上线”。本文用一个学习资源库接口，讲清 FastAPI 的路由、Pydantic 校验、依赖注入、SQLAlchemy 数据层、错误处理与测试。目标是交付一组能被前端联调、能被 pytest 覆盖的接口。

## 前置知识

- Python：函数、类、类型注解、虚拟环境、`pip`。
- HTTP：方法、状态码、请求头、JSON 请求体。
- SQL：能写 SELECT、INSERT、UPDATE、DELETE 与简单 JOIN。

## 知识点拆解

### 知识点 1：最小服务

**概念**：创建虚拟环境，安装 `fastapi uvicorn pydantic`，启动 `uvicorn main:app --reload`。

**为什么重要**：掌握路径参数、查询参数、请求体、响应模型与自动生成的 `/docs`。用 `curl` 或 HTTP 客户端完成一次请求。```python from fastapi import FastAPI, HTTPException from pydantic import BaseModel, Field app = FastAPI() class ResourceCreate(BaseModel): title: str = Field(min_length=2, max_length=80) url: str level: str = "BEGINNER" @app.post("/resources", status_code=201) def create_resource(payload: ResourceCreate): if payload.level not in {"BEGINNER", "INTERMEDIATE", "ADVANCED"}: raise HTTPException(status_code=422, detail="level 不合法") return {"code": 0, "data": {"id": "demo", **payload.model_dump()}} ```

**易错点**：在 `async def` 中调用同步阻塞库，导致事件循环被卡住。

**可执行练习**：实现学习资源的列表、详情、新增、修改、删除五个接口，列表支持分页与关键字筛选。

### 知识点 2：校验与分层

**概念**：把路由、业务逻辑、数据访问拆开：`router` 只负责参数与响应，`service` 负责业务规则，`repository` 负责 SQL。

**为什么重要**：Pydantic 模型区分创建、更新、响应，避免把数据库实体直接暴露给前端。统一错误结构，区分 400、401、403、404、409、422。

**易错点**：把 ORM 实体直接作为响应模型，泄露内部字段或触发懒加载错误。

**可执行练习**：为创建与更新定义不同的 Pydantic 模型，验证非法 `level` 返回 422。

### 知识点 3：数据层

**概念**：用 SQLAlchemy 定义模型与会话，掌握 `select`、`insert`、`update`、`delete`、分页与事务。

**为什么重要**：数据库连接串从环境变量读取，不写进代码。用 Alembic 或等价迁移工具管理表结构。写接口前先设计索引与唯一约束。

**易错点**：每个请求新建数据库连接且不关闭，连接池很快耗尽。

**可执行练习**：用 SQLAlchemy 建两张表（资源、标签），实现多对多关联查询。

### 知识点 4：鉴权与健壮性

**概念**：用依赖注入读取 Bearer Token，校验登录态与权限。

**为什么重要**：处理重复提交：业务唯一键或幂等键。限制请求体大小、分页上限与超时；对外部调用设置重试与熔断。日志中不打印密码、令牌与个人敏感信息。

**易错点**：只校验前端，不校验后端；非法参数直接写入数据库。

**可执行练习**：增加 Bearer Token 鉴权，未登录返回 401，普通用户删除他人资源返回 403。

### 知识点 5：测试与部署

**概念**：用 `pytest` + `TestClient` 覆盖正常路径、参数非法、资源不存在、权限不足与重复提交。

**为什么重要**：测试使用独立临时数据库，不污染开发库。生产用 Uvicorn/Gunicorn 启动，配置环境变量、健康检查与日志轮转。上线前再补三项检查：数据库迁移是否可在空库上完整执行、接口在无缓存冷启动时是否仍能在合理时间内响应、日志中是否残留调试用的完整请求体。三项都通过，才算从脚本走向服务。

**易错点**：用 `except Exception` 吞掉错误，日志里没有堆栈，排障困难。

**可执行练习**：用 pytest 写 10 个用例，覆盖成功、参数缺失、资源不存在、重复创建与分页边界。

## 可执行练习

1. 实现学习资源的列表、详情、新增、修改、删除五个接口，列表支持分页与关键字筛选。
2. 为创建与更新定义不同的 Pydantic 模型，验证非法 `level` 返回 422。
3. 用 SQLAlchemy 建两张表（资源、标签），实现多对多关联查询。
4. 增加 Bearer Token 鉴权，未登录返回 401，普通用户删除他人资源返回 403。
5. 用 pytest 写 10 个用例，覆盖成功、参数缺失、资源不存在、重复创建与分页边界。
6. 用 `curl` 完成一次完整联调，并保存请求与响应示例到 README。

## 常见误区

- 在 `async def` 中调用同步阻塞库，导致事件循环被卡住。
- 把 ORM 实体直接作为响应模型，泄露内部字段或触发懒加载错误。
- 每个请求新建数据库连接且不关闭，连接池很快耗尽。
- 只校验前端，不校验后端；非法参数直接写入数据库。
- 用 `except Exception` 吞掉错误，日志里没有堆栈，排障困难。
- 测试直接连开发数据库，跑一次测试污染一次数据。

## 参考链接

- FastAPI 官方文档：https://fastapi.tiangolo.com/
- Pydantic 官方文档：https://docs.pydantic.dev/
- SQLAlchemy 官方文档：https://docs.sqlalchemy.org/
- pytest 官方文档：https://docs.pytest.org/
