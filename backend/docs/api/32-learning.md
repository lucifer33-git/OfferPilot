# 学习资源库（32-learning）

> 产出：backend · 日期：2026-11-06 · 状态：已实现（v0.3.7）
> 关联迁移：`0016_learning_resources` · 关联脚本：`scripts/import_learning_resources.py`、`scripts/grant_admin.py`

## 1. 定位与数据来源

- 学习资源由数据库 `learning_resources` 驱动，后台可增删改、发布、归档、调权重；
- `backend/data/learning/` 中的 `index.json` 与 markdown **仅作首次种子**，导入后以库为准；
- 默认导入只补齐不存在的 `slug`，不覆盖后台编辑；需要强制同步时才使用 `--refresh`；
- 分类只有两类：`COMPUTER`（计算机类）、`FINANCE_ACCOUNTING`（金融/财会类）；
- 状态：`DRAFT`（草稿）、`PUBLISHED`（已发布）、`ARCHIVED`（已归档）；
- 公开接口只返回 `PUBLISHED`；草稿与归档一律按“不存在”处理（404 / `70011`），不泄露草稿存在性。

## 2. 管理员角色与首个管理员

- `users.role`：`USER` / `ADMIN`，默认 `USER`；`users.status` 仍是账号生命周期（`ACTIVE` / `DISABLED` / `DEACTIVATED`），语义不变；
- 管理接口依赖 `require_admin`：未登录 401 / `20001`，非管理员 403 / `20008`；
- 首个管理员不硬编码，二选一：
  1. **环境变量**：`ADMIN_BOOTSTRAP_STUDENT_IDS=2025111191`（逗号分隔多个学号）。启动时提升已注册账号；账号尚未注册只记日志，**不会导致启动失败**；该学号后续注册成功时会再次命中并自动提升。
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
| `category` | string | `COMPUTER` / `FINANCE_ACCOUNTING`；非法 422 / `70012` |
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

## 4. 用户接口：参考链接导入

### `POST /api/v1/learning/references`（Bearer，201）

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
- 兼容种子文档常用别名：`category` 支持 `计算机类` / `金融/财会类`；`level` 等同 `difficulty`；`minutes` 等同 `estimated_minutes`；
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
