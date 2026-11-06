---
id: backend-api
title: 后端接口设计基础
category: 计算机类
tags:
  - 后端
  - HTTP
  - FastAPI
  - 接口设计
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 75
status: PUBLISHED
sort_weight: 70
---

# 后端接口设计基础

理解一个 HTTP 接口从请求到响应需要哪些约定，能独立完成一个“可联调”的接口。

## 学习目标

- 能设计资源化的 URL、状态码与统一响应结构；
- 理解鉴权、参数校验、分页、幂等与错误码；
- 能用 FastAPI 写出一组可测试的接口。

## 建议路径

1. **HTTP 基础**：方法语义、状态码、请求头、JSON 请求体。
2. **资源设计**：名词化路径、避免动词堆叠、分页参数统一。
3. **鉴权**：Bearer Token、登录态、权限校验放在依赖层。
4. **校验与错误**：请求模型校验、业务错误码与 HTTP 状态码一一对应。
5. **测试**：正常路径、参数非法、权限不足、资源不存在。

## 最小接口示例

```python
from fastapi import Depends, FastAPI, Query
from pydantic import BaseModel

app = FastAPI()

class ItemCreate(BaseModel):
    name: str

@app.post("/items", status_code=201)
def create_item(payload: ItemCreate):
    return {"code": 0, "data": {"id": "demo", "name": payload.name}}

@app.get("/items")
def list_items(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=50)):
    return {"code": 0, "data": {"page": page, "page_size": page_size, "items": []}}
```

## 设计检查清单

- 同一失败场景是否始终返回同一个业务错误码？
- 列表接口是否返回 `total` 与 `has_next`？
- 写接口是否考虑重复提交（幂等键或唯一约束）？
- 敏感字段是否在响应中脱敏？

## 练习建议

- 为一个“学习资源库”设计列表/详情/新增三个接口；
- 写出 4 类错误码及对应 HTTP 状态码；
- 用 curl 或 httpie 完成一次完整联调。
