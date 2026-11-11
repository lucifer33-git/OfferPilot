# 学习资源库（32-learning）

> 产出：backend · 日期：2026-11-07 · 状态：已实现（v0.3.8）
> 关联迁移：`0016_learning_resources`、`0018_job_skill_profiles`、`0019_learning_resource_requests` · 关联脚本：`scripts/import_learning_resources.py`、`scripts/import_job_skill_profiles.py`、`scripts/grant_admin.py`

## 1. 定位与数据来源

- 学习资源由数据库 `learning_resources` 驱动，后台可增删改、发布、归档、调权重；
- `backend/data/learning/` 中的 `index.json` 与 markdown **仅作首次种子**，导入后以库为准；
- 默认导入只补齐不存在的 `slug`，不覆盖后台编辑；需要强制同步时才使用 `--refresh`；
- 分类按方向划分：求职方向 `COMPUTER`（计算机类）、`FINANCE_ACCOUNTING`（金融/财会类）；公共课方向 `ENGLISH_GRAMMAR`（英语语法）、`MATH_CALCULUS`（高等数学）、`MATH_LINEAR_ALGEBRA`（线性代数）、`MATH_PROB_STATS`（概率论与数理统计）；
- 状态：`DRAFT`（草稿）、`PUBLISHED`（已发布）、`ARCHIVED`（已归档）；
- 公开接口只返回 `PUBLISHED`；草稿与归档一律按“不存在”处理（404 / `70011`），不泄露草稿存在性。

## 2. 管理员角色与首个管理员

- `users.role`：`USER` / `SCHOOL_ADMIN` / `SUPER_ADMIN`（v0.7 起；历史 `ADMIN` 已迁移为 `SUPER_ADMIN`），默认 `USER`；`users.status` 仍是账号生命周期（`ACTIVE` / `DISABLED` / `DEACTIVATED`），语义不变；
- 管理接口依赖 `require_admin`：未登录 401 / `20001`，非管理员 403 / `20008`；
- 首个管理员不硬编码，二选一：
  1. **环境变量**：`ADMIN_BOOTSTRAP_STUDENT_IDS=2025111191:SUPER_ADMIN:SUFE`（逗号分隔多个条目，写法 `学号[:角色[:学校]]`；只写学号按 `SUPER_ADMIN` 兼容旧配置）。启动时提升已注册账号；账号尚未注册只记日志，**不会导致启动失败**；该学号后续注册成功时会再次命中并自动提升。详见 `36-admin-roles.md`。
  2. **脚本**：
     ```bash
     cd backend
     .venv/Scripts/python.exe scripts/grant_admin.py --student-id 2025111191
     # 回收
     .venv/Scripts/python.exe scripts/grant_admin.py --student-id 2025111191 --revoke
     ```

## 3. 公开接口（访客可读）

### 3.1 `GET /api/v1/learning/resources`

| 参数 | 类型 | 说明 |
|---|---|---|
| `category` | string | `COMPUTER` / `FINANCE_ACCOUNTING` / `ENGLISH_GRAMMAR` / `MATH_CALCULUS` / `MATH_LINEAR_ALGEBRA` / `MATH_PROB_STATS`；非法 422 / `70012` |
| `tag` | string[] | 可重复，精确匹配标签（大小写不敏感） |
| `audience` | string | 受众精确匹配，如 `实习`、`应届` |
| `difficulty` | string | `BEGINNER` / `INTERMEDIATE` / `ADVANCED`；非法 422 / `70012` |
| `q` | string | ≤64，匹配标题/摘要/标签 |
| `page` | int | ≥1，默认 1 |
| `page_size` | int | 1–50，默认 20 |

响应 `data`：

```json
{
  "items": [
    {
      "id": "python-foundation",
      "slug": "python-foundation",
      "title": "Python 基础与数据处理",
      "category": "COMPUTER",
      "category_label": "计算机类",
      "summary": "……",
      "tags": ["Python", "pandas"],
      "audience": ["实习", "应届"],
      "difficulty": "BEGINNER",
      "estimated_minutes": 45,
      "status": "PUBLISHED",
      "sort_weight": 100,
      "source_type": "SEED",
      "source_url": null,
      "fetched_at": null,
      "original_title": null,
      "created_at": "…",
      "updated_at": "…"
    }
  ],
  "page": 1,
  "page_size": 20,
  "total": 10,
  "has_next": false
}
```

列表不返回 `body_markdown`；排序固定为 `sort_weight DESC, created_at DESC`。

### 3.2 `GET /api/v1/learning/resources/{resource_id}`

- `resource_id` 即 `slug`；
- 返回完整元数据 + `body_markdown`；
- 不存在、草稿、归档均 404 / `70011`。

### 3.3 `GET /api/v1/learning/recommendations`（需登录 Bearer）

| 参数 | 类型 | 说明 |
|---|---|---|
| `plan_id` | string | 可选；指定学习计划，必须是当前用户所有；不存在 404 / `10002` |
| `limit` | int | 1–30，默认 10 |

- 未传 `plan_id` 时取当前用户最近的 `ACTIVE` 计划；
- 匹配依据：计划任务 `skill_name/skill_code` + `gap_summary.skills` 与资源 `tags`、标题；
- 无计划时返回 200，`reason=NO_ACTIVE_PLAN`、`items=[]`（不是错误）；
- 有计划但无命中时 `reason=NO_MATCH`。

```json
{
  "plan": {"id": "…", "title": "…", "target_job_title": "后端开发"},
  "reason": "MATCHED",
  "items": [
    {"resource": {"id": "python-foundation", "…": "…"}, "matched_skills": ["Python"], "score": 1}
  ],
  "matched_skills": ["Python", "SQL"]
}
```

## 4. 用户接口：参考链接导入（SCHOOL_ADMIN / SUPER_ADMIN）

### `POST /api/v1/learning/references`（**Bearer + SCHOOL_ADMIN / SUPER_ADMIN**，201）

> **权限变更（2026-11-07）**：该接口会让服务端向外抓取用户提交的任意 URL，属于高风险外发动作，已从“仅登录”收紧为 **管理员专属**。未登录 401 / `20001`，非管理员 403 / `20008`。前端按 `role === 'SCHOOL_ADMIN' || role === 'SUPER_ADMIN'` 隐藏入口只是体验层兜底，**权限判定由后端 `require_admin` 强制**。
>
> 本接口没有公开读接口；`GET /api/v1/learning/references` 未实现（会返回 405），不要调用。

请求：`{"url": "https://example.com/article"}`

保存为 `DRAFT` + `source_type=URL_IMPORT`，字段包含：

- `source_url`：最终抓取 URL；
- `fetched_at`：抓取时间（ISO 8601）；
- `original_title`：页面原始标题；
- `body_markdown`：清洗后的 markdown；
- `preview_markdown`：前 4000 字符预览；
- **绝不返回原始 HTML**。

错误码：

| code | HTTP | 场景 |
|---|---|---|
| `70014` | 422 | 地址非法：非 http/https、`file://`、内网/回环/保留地址、非 80/443 端口、含账号信息、解析到内网 |
| `70015` | 403 | robots.txt 明确 Disallow，或来源返回 401/403 |
| `70016` | 504 | 抓取或下载超时 |
| `70017` | 413 | 超过 `LEARNING_FETCH_MAX_BYTES` |
| `70018` | 422 | Content-Type 不是 `text/html` / `application/xhtml+xml`，或正文解析为空 |
| `70019` | 502 | DNS/网络/上游 HTTP 异常 |

抓取约束：

- 仅标准端口，重定向最多 3 次，每次重定向重新校验目标地址（防 SSRF）；
- 遵守同源 `robots.txt`（`User-agent: *` 的 Allow/Disallow 按最长匹配）；
- 默认超时 10 秒、大小上限 2,000,000 字节、缓存 6 小时；
- 清洗时丢弃 `script/style/nav/header/footer/aside/form/iframe` 等噪音；
- 抓取缓存目录 `backend/data/learning/.fetch_cache/`（已加入 `.gitignore`）。

### 4.1 与 `POST /learning/admin/resources/import` 的区别

| 维度 | `POST /learning/references` | `POST /learning/admin/resources/import` |
|---|---|---|
| 用途 | 提交**单个网页链接**，服务端抓取并清洗成待整理草稿 | **批量上传**本地 UTF-8 markdown 文件 |
| 输入 | JSON `{url}` | multipart `files`，单文件 ≤1MB |
| 服务端外发请求 | **有**（抓取任意 URL，带 SSRF/robots/大小/超时限制） | 无 |
| 产出 | 1 条 `DRAFT` + `source_type=URL_IMPORT`，附 `preview_markdown` | 按 front-matter 逐条导入/更新资源 |
| 权限 | ADMIN（2026-11-07 收紧） | ADMIN |
| 审计 action | `URL_IMPORT` | `IMPORT` |

两者互不替代：前端“从链接导入”应打 `/learning/references`；“批量上传 md”应打 `/learning/admin/resources/import`。

## 5. 管理接口（ADMIN）

| 接口 | 说明 |
|---|---|
| `GET /api/v1/learning/admin/resources` | 含草稿/归档；参数 `status`、`category`、`q`、`page`、`page_size` |
| `POST /api/v1/learning/admin/resources` | 新增；默认 `DRAFT`；`slug` 重复 409 / `70013` |
| `GET /api/v1/learning/admin/resources/{resource_id}` | 单条详情，含 `body_markdown`；草稿/归档对管理员可见 |
| `PATCH /api/v1/learning/admin/resources/{resource_id}` | 编辑任意字段、发布/下架/归档、调整 `sort_weight` |
| `POST /api/v1/learning/admin/resources/import` | multipart `files`，批量上传 UTF-8 markdown，读取 front-matter；单文件 ≤1MB |
| `GET /api/v1/learning/admin/resources/{resource_id}/audits` | 审计分页 |

新增/编辑请求字段：`title`、`category`、`summary`、`tags`（≤10）、`audience`（≤8）、`difficulty`、`estimated_minutes`、`body_markdown`、`status`、`sort_weight`、`slug`（仅新增）。

### 5.1 审计

每次变更写 `learning_resource_audits`：

- `actor_id`（管理员）、`action`、`resource_id`、`changed_fields`、`summary`、`created_at`；
- `action` ∈ `CREATE / UPDATE / PUBLISH / UNPUBLISH / ARCHIVE / SORT / IMPORT / URL_IMPORT`；
- 后台批量导入逐条写 `IMPORT`；URL 导入写 `URL_IMPORT`；
- 审计接口返回 `{items, page, page_size, total, has_next}`。

## 6. Front-matter 批量导入格式

```markdown
---
id: python-foundation
title: Python 基础与数据处理
category: COMPUTER
tags: [Python, pandas]
audience:
  - 实习
  - 应届
difficulty: BEGINNER
estimated_minutes: 45
status: PUBLISHED
sort_weight: 100
summary: 一句话摘要
---

# 正文…
```

- `id` 缺省时用文件名；
- 兼容种子文档常用别名：`category` 支持 `计算机类` / `金融/财会类` / `英语语法` / `高等数学` / `线性代数` / `概率论与数理统计`；`level` 等同 `difficulty`；`minutes` 等同 `estimated_minutes`；
- `category` 非法 / 正文为空 / 缺标题 → 该文件可读失败，其他文件继续；
- 管理端批量导入等同 `--refresh`（按 front-matter 更新已有 slug）；CLI 默认不覆盖。

## 7. 种子导入脚本

```bash
cd backend
# 首次导入（只插入缺失资源）
.venv/Scripts/python.exe scripts/import_learning_resources.py
# 按文件内容强制更新
.venv/Scripts/python.exe scripts/import_learning_resources.py --refresh
# 直接扫描目录（读取 front-matter）
.venv/Scripts/python.exe scripts/import_learning_resources.py --dir data/learning
```

输出 JSON：`{inserted, updated, skipped, items, failures}`；失败不静默，全部失败返回非 0。

公共课资源（英语语法 / 高等数学 / 线性代数 / 概率论与数理统计）单独提供幂等脚本，只处理 index 中这四个分类，不触碰原有求职资源：

```bash
cd backend
.venv/Scripts/python.exe scripts/import_common_courses.py
# 按文件内容更新已有公共课资源（默认跳过已存在项，保护后台编辑）
.venv/Scripts/python.exe scripts/import_common_courses.py --refresh
```

脚本输出 `{inserted, updated, skipped, by_category, items}`，`by_category` 为各方向新增/更新/跳过条数。

## 8. 学习规划响应的模板标识（统一口径）

`POST /api/v1/study-plans`、`GET /api/v1/study-plans`、`GET /api/v1/study-plans/{plan_id}` 返回的 `plan` / `items[]` 顶层统一提供：

| 字段 | 类型 | 语义 |
|---|---|---|
| `generated_by` | string | `model`：真实模型或预生成内容；`template`：规则模板兜底 |
| `is_placeholder` | bool | `true` 表示内容为模板生成，前端必须展示“模板生成”提示 |
| `generator` | object | 内部追溯：`{mode, source, degraded, degrade_reason}`；`mode` 保留 `llm` / `rule-based` 原始值 |

- 库内 `study_plans.generated_by` 仍保留 `llm` / `rule-based`，对外序列化时才归一为 `model` / `template`；
- 求职报告使用同一套口径，见 `01-user-api.md` §1.6；
- 前端判断“是否需要提示”只认 `generated_by` / `is_placeholder`，不要解析 `generator.mode`。

## 9. 资料需求反馈

### 9.1 `POST /api/v1/learning/resource-requests`（需登录 Bearer）

用于学生在“该方向资源补充中”后提交想要的岗位方向。

请求体（字段名兼容 `targetJobTitle` / `job_title` / `target_job` 与 `description` / `remark`）：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `target_job_title` | string | 是 | 1–128 字符，目标岗位词 |
| `note` | string | 否 | ≤500 字符，补充说明 |

- 限流：同一登录用户 **5 次/小时**，超出 429 / `10004`（带 `Retry-After`）；
- 去重：同一用户 + 同一岗位词（忽略首尾空白与大小写）**24 小时内只保留 1 条**；重复提交返回原记录，`created=false`，HTTP 200；
- 首次创建 HTTP 201，`created=true`；
- 服务端会尝试把岗位词匹配到岗位-技能映射：命中给 `role_key` / `role_name` 与 `direction_status=MATCHED`，未命中给 `RESOURCE_PENDING`；
- 记录字段：`id`、`user_id`、`target_job_title`、`role_key`、`role_name`、`direction_status`、`detected_skills`、`source="RESOURCE_REQUEST"`、`note`、`status="PENDING"`、`created_at`。

```json
{
  "id": "…",
  "user_id": "…",
  "target_job_title": "前端开发工程师",
  "role_key": "frontend",
  "role_name": "前端开发",
  "direction_status": "MATCHED",
  "detected_skills": ["JavaScript", "Vue", "React"],
  "source": "RESOURCE_REQUEST",
  "note": "想学 Vue3",
  "status": "PENDING",
  "created_at": "2026-11-07T11:52:36+08:00",
  "created": true,
  "duplicate_window_hours": 24
}
```

### 9.2 `GET /api/v1/learning/admin/resource-requests`（ADMIN）

按岗位词聚合，便于按需求热度排优先级。

| 参数 | 类型 | 说明 |
|---|---|---|
| `status` | string | `PENDING` / `RESOLVED` / `IGNORED`；非法 422 / `70012` |
| `page` | int | ≥1，默认 1 |
| `page_size` | int | 1–50，默认 20 |

响应 `data`：`{items: [{target_job_title, role_key, role_name, count, pending_count, latest_at}], page, page_size, total, has_next}`，按 `count DESC`、最近提交时间倒序。

> 学习规划自动写入的缺口反馈仍走 `GET /api/v1/learning/admin/demand-feedback`；本接口只聚合 `source=RESOURCE_REQUEST` 的学生主动提交。

## 10. 学习规划知识点结构（v2，2026-11-11）

> 关联迁移：`0027_study_plan_knowledge_points` · 关联代码：`backend/ai/prompts.py`、`backend/app/services/study_plan.py`

学习规划自 v2 起**按知识点组织**，不再输出“阶段 + 小时”或“预计 X 周”：

- `POST /api/v1/study-plans` 请求体仅保留 `target_job_id`、`target_job_title`、`focus`；`horizon_weeks` 已移除（旧客户端传该字段会 422）；
- 响应的 `plan` 不再返回 `horizon_weeks`，`tasks[]` 不再返回 `week_index`、`estimated_hours`；
- 库内 `study_plan_tasks.estimated_hours` / `week_index` 保留给历史数据，新任务写 `estimated_hours=0`、`week_index=1`。

`tasks[]`（知识点）字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 任务 id |
| `title` | string | 具体知识点名，不允许“阶段一”这类空壳标题 |
| `category` | string | `concept` / `method` / `calculation` / `application` / `common_error` |
| `summary` | string | 知识点总结，≥150 字，禁止“了解/熟悉/掌握”等空话；旧数据回退 `description` |
| `key_points` | string[] | 3–6 条要点短句；旧数据为 `[]` |
| `exercises` | object[] | ≥2 道练习；旧数据为 `[]` |
| `exercises[].question` | string | 题干 |
| `exercises[].answer` | string | 参考答案 |
| `exercises[].explanation` | string | 解析 |
| `exercises[].difficulty` | string | `basic` / `medium` / `hard` |
| `source_hint` | string \| null | 站内学习资源标题；没有则为 `null` |
| `status` | string | `TODO` / `DOING` / `DONE` |
| `priority` | string | `HIGH` / `MEDIUM` / `LOW` |

降级口径：

- 未配置模型 key：模板从 `learning_resources` 中 `PUBLISHED` 资源正文抽取知识点（标题去掉“阶段 N：”与“（N 小时）”），`generated_by=template`、`is_placeholder=true`；
- 资源不足时用岗位技能缺口拼装知识点（`summary` 仍 ≥150 字），不编造学科结论；
- 模型输出不符合 v2 schema（含时长字段、总结过短、练习不足 2 题）时回退模板，原因写入 `generator.degrade_reason`。
