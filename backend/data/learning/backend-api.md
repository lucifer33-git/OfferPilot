---
id: backend-api
title: 后端接口设计基础：REST 与 API 设计
category: 计算机类
tags:
  - 后端
  - REST
  - HTTP
  - FastAPI
  - 接口设计
  - 幂等
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 90
status: PUBLISHED
sort_weight: 102
---

# 后端接口设计基础：REST 与 API 设计

## 这篇解决什么问题

接口是前后端协作的契约。很多项目不是功能写不出来，而是接口字段随意、状态码混乱、失败重试导致重复写入。本文给出一套可落地的 REST 设计规范：资源化 URL、正确的方法与状态码、统一响应结构、分页、鉴权、幂等与错误码，并配有 FastAPI 最小示例和联调检查清单。

## 前置知识

- HTTP 基础：请求方法、状态码、请求头、JSON 请求体。
- 会写一个最简单的 Web 服务，了解路由与处理函数。
- 了解数据库唯一约束与事务的基本概念。

## 知识点拆解

### 知识点 1：资源化设计

**概念**：URL 用名词表示资源，不用动词堆叠：`GET /resources`、`GET /resources/{id}`、`POST /resources`、`PATCH /resources/{id}`、`DELETE /resources/{id}`。

**为什么重要**：集合用复数，层级不超过两层。查询参数负责过滤、排序、分页；不要把复杂条件塞进路径。

**易错点**：URL 里堆动词，如 `/getResourceList`，失去 REST 的资源语义。

**可执行练习**：为学习资源库设计列表、详情、新增、修改、删除五个接口，写出 URL、方法、状态码与字段。

### 知识点 2：方法与状态码

**概念**：GET 只读且可缓存，POST 创建，PUT 全量替换，PATCH 局部更新，DELETE 删除。

**为什么重要**：创建成功返回 201，删除成功可返回 204，参数错误 400 或 422，未登录 401，无权限 403，资源不存在 404，冲突 409。业务错误码放在响应体中，但 HTTP 状态码必须语义正确。

**易错点**：所有错误都返回 200，前端只能靠 `code` 判断，监控与缓存全部失效。

**可执行练习**：设计统一错误码表，至少覆盖参数错误、未登录、无权限、不存在与冲突。

### 知识点 3：响应结构与分页

**概念**：统一响应结构 `{code, message, data}`，错误时 `data` 为 `null` 或包含字段级错误。

**为什么重要**：列表返回 `items`、`page`、`page_size`、`total`，并说明是否使用游标分页。分页上限要限制，避免一次拉取全量数据。时间统一用 ISO 8601 或时间戳，并写明时区。

**易错点**：分页只返回 `items`，不返回总数，前端无法渲染页码。

**可执行练习**：实现分页接口，限制 `page_size <= 50`，返回 `total` 与 `has_next`。

### 知识点 4：鉴权、幂等与安全

**概念**：登录态用 Bearer Token 或 Cookie，权限校验放在依赖/中间件层。

**为什么重要**：写接口考虑重复提交：用幂等键、业务唯一约束或状态机。对外错误信息不泄露堆栈、SQL 与内部路径。敏感字段脱敏；上传接口校验类型与大小；所有输入都要服务端校验。

**易错点**：写接口没有幂等设计，用户双击就产生两条订单。

**可执行练习**：给创建接口加幂等键，验证同键同参重复请求只创建一条记录。

### 知识点 5：文档与联调

**概念**：用 OpenAPI 生成接口文档，写清请求字段、响应字段、错误码与鉴权要求。

**为什么重要**：提供 curl 示例与环境地址。联调前先用接口测试覆盖正常、参数非法、权限不足、资源不存在与重复提交五类场景。```python from fastapi import FastAPI, Header, HTTPException from pydantic import BaseModel class ResourceCreate(BaseModel): title: str url: str @app.post("/resources", status_code=201) def create_resource( payload: ResourceCreate, idempotency_key: str = Header(..., min_length=8, max_length=64), ): if not payload.title.strip(): raise HTTPException(status_code=422, detail="title 不能为空") return {"code": 0, "message": "ok", "data": {"id": "demo"}} ```

**易错点**：把数据库实体直接序列化，泄露内部字段与敏感信息。

**可执行练习**：用 curl 完成正常、缺参、未登录、资源不存在四次请求，保存请求与响应示例。

## 可执行练习

1. 为学习资源库设计列表、详情、新增、修改、删除五个接口，写出 URL、方法、状态码与字段。
2. 设计统一错误码表，至少覆盖参数错误、未登录、无权限、不存在与冲突。
3. 实现分页接口，限制 `page_size <= 50`，返回 `total` 与 `has_next`。
4. 给创建接口加幂等键，验证同键同参重复请求只创建一条记录。
5. 用 curl 完成正常、缺参、未登录、资源不存在四次请求，保存请求与响应示例。
6. 用 OpenAPI 页面检查文档字段是否与实际响应一致，发现不一致就修。

## 常见误区

- URL 里堆动词，如 `/getResourceList`，失去 REST 的资源语义。
- 所有错误都返回 200，前端只能靠 `code` 判断，监控与缓存全部失效。
- 分页只返回 `items`，不返回总数，前端无法渲染页码。
- 写接口没有幂等设计，用户双击就产生两条订单。
- 把数据库实体直接序列化，泄露内部字段与敏感信息。
- 文档只在聊天里发，没有随代码更新，联调时字段对不上。

## 参考链接

- MDN HTTP 文档：https://developer.mozilla.org/zh-CN/docs/Web/HTTP
- FastAPI 官方文档：https://fastapi.tiangolo.com/
- OpenAPI 规范：https://spec.openapis.org/oas/latest.html
- RFC 9110 HTTP 语义：https://www.rfc-editor.org/rfc/rfc9110
