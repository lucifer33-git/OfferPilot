# OfferPilot 项目状态文档

> 维护者：productAG
> 更新时间：2026-11-01 17:50 +08:00
> 接口契约版本：`api-contract v0.0-draft`（PRD 第 6 章仅定义范围，正式契约待 M1）

## 已完成

| 产出 | 产出者 | 状态 |
|---|---|---|
| `docs/data/数据清单-v0.1.md`（11 数据域、字段明细、缺口口径、Mock 设计、D1–D5） | dataAG | 草稿·待审计 |
| `docs/develop/` 6 张静态原型页（index/search/report/resume/learn/community） | — | 已存在 |
| `frontend/` Vue3 + Element Plus 脚手架 | — | 已存在，无业务代码 |
| `docs/product/PRD-v0.1.md`（多视角软件定义、US/AC、页面清单、D1–D5 建议、交接清单、里程碑） | productAG | 草稿·待审计 |

## 待办（阻塞项在前）

1. 🔴 **人类审计**：PRD v0.1 + 数据清单 v0.1，并裁决 D1–D5（PM 建议见 PRD 第 5 章）
2. 🟡 M1：dataAG 产出 `seed.sql` / `mock/*.json` / 异常样本集（依赖 #1）
3. 🟡 M1：dbmsAG 建库 + 画像/岗位 API（依赖 #1）
4. 🟡 M1：前端 6 页路由 + MSW 接入
5. 🟢 M2–M4 见 PRD 第 7 章里程碑

## 已知风险

见 PRD 第 8 章（R1 缺口指数误读 / R2 数据授权 / R3 LLM 编造 / R4 单校渗透 / R5 降级偷懒）。

## 变更记录

| 时间 | 变更 |
|---|---|
| 2026-11-01 | 初版创建：登记 PRD v0.1 与项目现状 |
