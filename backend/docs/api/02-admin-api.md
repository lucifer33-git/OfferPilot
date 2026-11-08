# 02 · 管理端接口契约（面向平台运营人员）

> 契约版本：**v1.1**（2026-11-08）· 产出者：backend-ai
> 依赖：[00-conventions.md](./00-conventions.md)（信封、错误码、校验、幂等、异步任务），本文不重复定义。
> 前缀：`/api/v1/admin/**` · 鉴权：`Authorization: Bearer <access_token>`（**用户身份令牌**）+ 角色校验。
>
> **实现状态**：第 7 章「平台内容审核」已落地并通过测试；其余章节仍为规划稿，路径与字段以对应实现章节为准。
> 角色模型以实现为准：`USER` / `SCHOOL_ADMIN` / `SUPER_ADMIN`。本文历史章节中的 `OPERATOR` / `AUDITOR`
> 为早期规划概念，尚未实现。内容审核接口统一使用 `require_admin`，即 `SCHOOL_ADMIN` 或 `SUPER_ADMIN`。

**接口总览**

| 分组 | 前缀 | 数量 |
|---|---|---|
| 管理员认证 | `/api/v1/admin/auth` | 6 |
| 管理员账号 | `/api/v1/admin/admins` | 6 |
| 用户账号管理 | `/api/v1/admin/users` | 5 |
| 岗位数据维护 | `/api/v1/admin/jobs` | 8 |
| 平台内容审核（已实现） | `/api/v1/admin/moderation` | 6 |
| 系统配置 | `/api/v1/admin/configs` | 3 |
| 审计日志 | `/api/v1/admin/audit-logs` | 1 |
| 数据统计看板 | `/api/v1/admin/stats` | 5 |
| **合计** | | **40** |

---

## 1 权限点与角色矩阵

| 权限点 | 说明 | SUPER_ADMIN | OPERATOR | AUDITOR |
|---|---|---|---|---|
| `admin:manage` | 管理员账号增删改、重置密码 | ✅ | ❌ | ❌ |
| `user:read` | 查看用户列表与详情 | ✅ | ✅ | ✅ |
| `user:write` | 禁用/启用、删除、重置用户密码 | ✅ | ✅ | ❌ |
| `job:read` | 查看岗位 | ✅ | ✅ | ✅ |
| `job:write` | 新增/编辑/上下架/导入岗位 | ✅ | ✅ | ❌ |
| `content:review` | 内容审核与举报处置 | ✅ | ✅ | ✅ |
| `config:read` | 查看系统配置 | ✅ | ❌ | ❌ |
| `config:write` | 修改系统配置 | ✅ | ❌ | ❌ |
| `stats:read` | 数据看板 | ✅ | ✅ | ❌ |
| `audit:read` | 审计日志 | ✅ | ❌ | ❌ |

- 权限点由服务端按 `role` 实时映射，**不信任令牌内声明**。
- 越权 → `403 / 20008`；账号禁用 → `403 / 20006`；用户令牌访问 → `403 / 20009`。
- 下表每个接口标注「所需权限点」；`—` 表示登录即可（所有角色）。

## 2 数据模型

### 2.1 AdminAccount

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `username` | string | 登录名，4–32，`^[a-zA-Z][a-zA-Z0-9_]*$` |
| `display_name` | string | 显示名，1–32 |
| `role` | string | `SUPER_ADMIN` / `OPERATOR` / `AUDITOR` |
| `status` | string | `ACTIVE` / `DISABLED` |
| `last_login_at` | string \| null | |
| `created_at` / `updated_at` | string | |

### 2.2 AdminUserSummary（用户视角）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `nickname` | string | |
| `phone_masked` / `email_masked` | string \| null | 脱敏；完整值需 `user:pii` 权限（本期不开放） |
| `school` / `major` / `graduation_year` | string \| null | |
| `status` | string | `ACTIVE` / `DISABLED` / `DEACTIVATED` |
| `report_count` / `resume_count` / `post_count` | int | 聚合计数 |
| `last_active_at` | string \| null | |
| `remark` | string \| null | 运营备注，仅管理端可见 |
| `created_at` / `updated_at` | string | |

### 2.3 AdminJob（岗位管理视角）

在用户端 `Job` 基础上追加：

| 字段 | 类型 | 说明 |
|---|---|---|
| `created_by` / `updated_by` | string | 管理员 ID |
| `import_batch_id` | string \| null | 批量导入批次 |
| `offline_reason` | string \| null | 下架原因 |
| `view_count` | int | 用户端曝光量 |

### 2.4 ModerationItem（审核对象）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 帖子/评论 ID |
| `type` | string | `POST` / `COMMENT` |
| `title` | string \| null | 帖子标题；评论为 null |
| `content_snapshot` | string | 提交时的内容快照（审核后仍可追溯） |
| `author` | object | `{id, nickname}` |
| `risk_labels` | string[] | 机器风控标签，如 `AD`/`ABUSE`/`POLITICS` |
| `status` | string | `PENDING` / `APPROVED` / `REJECTED` / `HIDDEN` |
| `submitted_at` | string | |
| `reviewed_at` / `reviewer` | string \| null | |

### 2.5 ReportTicket（举报工单）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `target_type` / `target_id` | string | `POST` / `COMMENT` / `USER` + 资源 ID |
| `reason` | string | `SPAM` / `ABUSE` / `ILLEGAL` / `MISINFORMATION` / `OTHER` |
| `detail` | string \| null | 举报人补充说明 |
| `reporter` | object | `{id, nickname}` |
| `status` | string | `PENDING` / `RESOLVED` / `DISMISSED` |
| `resolution` | string \| null | 处置说明 |
| `created_at` / `resolved_at` | string | |

### 2.6 SystemConfig

| 字段 | 类型 | 说明 |
|---|---|---|
| `key` | string | 配置键，`^[a-z][a-z0-9_.]{2,63}$` |
| `value` | any | 值，类型由 `value_type` 约束 |
| `value_type` | string | `STRING` / `INT` / `BOOL` / `JSON` |
| `description` | string | 用途说明（必填，禁止无文档配置） |
| `is_read_only` | bool | 系统内置项为 true |
| `updated_at` / `updated_by` | string | |

### 2.7 AuditLog

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `admin_id` / `admin_username` | string | 操作人 |
| `action` | string | 如 `USER.DELETE`、`JOB.UPDATE`、`CONFIG.UPDATE` |
| `target_type` / `target_id` | string | 操作对象 |
| `before` / `after` | object \| null | 变更前后摘要（不含 PII 明文） |
| `ip` / `user_agent` | string | |
| `created_at` | string | |

### 2.8 StatsOverview

| 字段 | 类型 | 说明 |
|---|---|---|
| `total_users` | int | 累计注册（不含已注销） |
| `new_users_today` | int | 今日新增 |
| `active_users_7d` | int | 7 日活跃（有任意登录或写操作） |
| `total_jobs` / `published_jobs` | int | 岗位总数 / 在架数 |
| `open_gap_total` | int | 全部在架岗位缺口人数之和 |
| `pending_moderation` | int | 待审内容 + 待处理举报 |
| `reports_generated_7d` | int | 近 7 日生成报告数 |
| `ai_success_rate_7d` | number | AI 任务成功率，0–1 |
| `generated_at` | string | |

---

## 3 管理员认证（`/api/v1/admin/auth`）

### 3.1 管理员登录

```
POST /api/v1/admin/auth/login
```

- **鉴权**：无 · **权限点**：—
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `username` | string | 是 | 4–32 |
| `password` | string | 是 | 8–64 |

- **成功 `200`**

```json
{
  "code": 0, "message": "ok",
  "data": { "admin": { "...": "AdminAccount" }, "tokens": { "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "Bearer", "expires_in": 7200 } },
  "request_id": "...", "server_time": "..."
}
```

- **错误**：`401/20005` 账号或密码错误；`403/20006` 已禁用；`429/20010` 连续失败锁定

### 3.2 刷新令牌

```
POST /api/v1/admin/auth/refresh
```

- **鉴权**：无（凭 refresh_token）· **权限点**：—
- **请求体**：`refresh_token`（string，必填）
- **成功 `200`**：`data.tokens`（access 2 h + 轮换后的 refresh 12 h）
- **错误**：`401/20004`

### 3.3 退出登录

```
POST /api/v1/admin/auth/logout
```

- **鉴权**：Bearer · **权限点**：—
- **请求体**：`refresh_token`（必填）、`logout_all`（bool，可选）
- **成功 `200`**：`data.revoked_count`
- **错误**：`401/20003`

### 3.4 当前管理员信息

```
GET /api/v1/admin/auth/me
```

- **鉴权**：Bearer · **权限点**：—
- **成功 `200`**：`data.admin`（AdminAccount）+ `data.permissions`（string[]，当前角色权限点集合）
- **错误**：`401/20003`、`403/20006`

### 3.5 修改自己的密码

```
PUT /api/v1/admin/auth/password
```

- **鉴权**：Bearer · **权限点**：—
- **请求体**：`old_password`（必填）、`new_password`（必填，8–64，含字母与数字）
- **成功 `200`**：`data.revoked_count`（其他会话全部失效）
- **错误**：`401/20005`；`422/30004`

### 3.6 获取破坏性操作确认令牌

```
POST /api/v1/admin/auth/confirmations
```

- **鉴权**：Bearer · **权限点**：—
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `password` | string | 是 | 当前管理员密码 |
| `action` | string | 是 | 将要执行的动作，如 `USER.DELETE`、`CONFIG.UPDATE` |

- **成功 `200`**：`data = { "confirm_token": "cfm_...", "expires_in": 300 }`
- **错误**：`401/20005` 密码错误；`429/20010` 5 分钟内超过 3 次

---

## 4 管理员账号管理（`/api/v1/admin/admins`）

> 全部接口需要 `admin:manage`（仅 SUPER_ADMIN）。新增、删除、重置密码需 `X-Confirm-Token`。

### 4.1 管理员列表

```
GET /api/v1/admin/admins
```

- **鉴权**：Bearer · **权限点**：`admin:manage`
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `q` | string | 否 | 匹配 username / display_name |
| `role` | string | 否 | 枚举过滤 |
| `status` | string | 否 | `ACTIVE` / `DISABLED` |
| `page` / `page_size` | int | 否 | 通用约定 |

- **成功 `200`**：`data.items`（AdminAccount[]），不含密码字段
- **错误**：`403/20008`

### 4.2 新增管理员

```
POST /api/v1/admin/admins
```

- **鉴权**：Bearer · **权限点**：`admin:manage` · **请求头**：`X-Confirm-Token`（必需）
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `username` | string | 是 | 4–32，唯一 |
| `display_name` | string | 是 | 1–32 |
| `role` | string | 是 | 枚举 |
| `initial_password` | string | 是 | 8–64；首次登录强制修改 |

- **成功 `201`**：`data.admin`（AdminAccount）
- **错误**：`409/90002` 用户名已存在；`403/20008` 缺少确认令牌；`422/10001`

### 4.3 管理员详情

```
GET /api/v1/admin/admins/{admin_id}
```

- **鉴权**：Bearer · **权限点**：`admin:manage`
- **成功 `200`**：`data.admin`
- **错误**：`404/90001`

### 4.4 修改管理员

```
PATCH /api/v1/admin/admins/{admin_id}
```

- **鉴权**：Bearer · **权限点**：`admin:manage`
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `display_name` | string | 否 | 1–32 |
| `role` | string | 否 | 变更角色；降级自己 → 409/90003 |
| `status` | string | 否 | `ACTIVE` / `DISABLED`；禁用自己 → 409/90003 |

- **成功 `200`**：`data.admin`
- **错误**：`404/90001`；`409/90003` 自操作或降级最后一个 SUPER_ADMIN；`422/10001`

### 4.5 删除管理员

```
DELETE /api/v1/admin/admins/{admin_id}
```

- **鉴权**：Bearer · **权限点**：`admin:manage` · **请求头**：`X-Confirm-Token`（必需）
- **成功 `204`**（软删除，保留审计关联）
- **错误**：`409/90003` 删除自己或最后一个 SUPER_ADMIN；`404/90001`

### 4.6 重置管理员密码

```
POST /api/v1/admin/admins/{admin_id}/password-resets
```

- **鉴权**：Bearer · **权限点**：`admin:manage` · **请求头**：`X-Confirm-Token`（必需）
- **请求体**：`new_password`（必填，8–64）
- **成功 `200`**：`data.revoked_count`（目标管理员全部会话失效，下次登录强制改密）
- **错误**：`404/90001`；`422/30004`

---

## 5 用户账号管理（`/api/v1/admin/users`）

### 5.1 用户列表

```
GET /api/v1/admin/users
```

- **鉴权**：Bearer · **权限点**：`user:read`
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `q` | string | 否 | 昵称、手机号后 4 位、学校、专业 |
| `status` | string | 否 | `ACTIVE` / `DISABLED` / `DEACTIVATED` |
| `school` | string | 否 | 精确匹配 |
| `major` | string | 否 | 精确匹配 |
| `graduation_year` | int | 否 | |
| `registered_from` / `registered_to` | string | 否 | `YYYY-MM-DD`，闭区间 |
| `sort` | string | 否 | `-created_at`（默认）/`-last_active_at` |
| `page` / `page_size` | int | 否 | 通用约定 |

- **成功 `200`**：`data.items`（AdminUserSummary[]）
- **错误**：`403/20008`；`422/10001`

### 5.2 用户详情

```
GET /api/v1/admin/users/{user_id}
```

- **鉴权**：Bearer · **权限点**：`user:read`
- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "user": { "...": "AdminUserSummary" }, "stats": { "report_count": 3, "resume_count": 2, "post_count": 5, "last_report_at": "2026-10-30T10:00:00+08:00" }, "recent_actions": [ { "action": "USER.LOGIN", "at": "2026-11-01T09:00:00+08:00" } ] }, "request_id": "...", "server_time": "..." }
```

- **错误**：`404/30002`；`403/20008`

### 5.3 修改用户状态

```
PATCH /api/v1/admin/users/{user_id}
```

- **鉴权**：Bearer · **权限点**：`user:write`
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `status` | string | 否 | `ACTIVE` / `DISABLED`；置 `DISABLED` 后该用户全部令牌立即失效 |
| `remark` | string | 否 | ≤ 200，运营备注 |

- **成功 `200`**：`data.user`
- **错误**：`404/30002`；`409/30005` 对已注销账号操作；`403/20008`

### 5.4 删除用户

```
DELETE /api/v1/admin/users/{user_id}
```

- **鉴权**：Bearer · **权限点**：`user:write` · **请求头**：`X-Confirm-Token`（必需）
- **请求体**：`reason`（string，必填，≤ 200，写入审计）
- **成功 `204`**（软删除；关联帖子置 `HIDDEN`，报告与简历保留 180 天后物理清除）
- **错误**：`404/30002`；`403/20008`

### 5.5 重置用户密码

```
POST /api/v1/admin/users/{user_id}/password-resets
```

- **鉴权**：Bearer · **权限点**：`user:write`
- **请求体**：`notify_via`（string，必填，`SMS` / `NONE`，`NONE` 时生成一次性临时密码并仅在响应返回一次）
- **成功 `200`**：`data = { "temporary_password": "Xk7#...", "expires_at": "..." }`（`notify_via=SMS` 时 `temporary_password` 为 null）
- **错误**：`404/30002`；`422/10001`；`403/20008`

---

## 6 岗位数据维护（`/api/v1/admin/jobs`）

### 6.1 岗位列表

```
GET /api/v1/admin/jobs
```

- **鉴权**：Bearer · **权限点**：`job:read`
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `q` | string | 否 | 岗位名 / 企业名 |
| `status` | string | 否 | `DRAFT` / `PUBLISHED` / `OFFLINE` / `ARCHIVED` |
| `industry_code` | string | 否 | |
| `city` | string | 否 | |
| `source` | string | 否 | 数据来源 |
| `sort` | string | 否 | `-created_at`（默认）/`-published_at`/`-gap_count` |
| `page` / `page_size` | int | 否 | 通用约定 |

- **成功 `200`**：`data.items`（AdminJob[]，含 `status`、`view_count`、`updated_by`）
- **错误**：`403/20008`

### 6.2 新增岗位

```
POST /api/v1/admin/jobs
```

- **鉴权**：Bearer · **权限点**：`job:write`
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | 是 | 1–64 |
| `company_name` | string | 是 | 1–64 |
| `industry_code` | string | 是 | 必须存在于字典 |
| `city` | string | 是 | ≤ 32 |
| `salary_min` / `salary_max` | int | 是 | 0–1,000,000，`min ≤ max` |
| `education_required` | string | 是 | 枚举，可 `UNLIMITED` |
| `majors` | string[] | 否 | ≤ 10 |
| `skills` | object[] | 否 | `[{code, required_level}]`，≤ 20 |
| `headcount` | int | 是 | 1–9999 |
| `description` | string | 是 | ≤ 5000 |
| `requirements` | string | 是 | ≤ 5000 |
| `source` | string | 是 | `MANUAL` / `PARTNER` / `CRAWL` |
| `status` | string | 否 | 默认 `DRAFT` |

- **成功 `201`**：`data.job`（AdminJob），`Location: /api/v1/admin/jobs/{job_id}`
- **错误**：`422/40002` 薪资区间或字典项非法；`403/20008`

### 6.3 岗位详情

```
GET /api/v1/admin/jobs/{job_id}
```

- **鉴权**：Bearer · **权限点**：`job:read`
- **成功 `200`**：`data.job`（AdminJob）+ `data.stats = {view_count, applicant_count_30d, gap_count, offline_reason}`
- **错误**：`404/40001`

### 6.4 编辑岗位

```
PATCH /api/v1/admin/jobs/{job_id}
```

- **鉴权**：Bearer · **权限点**：`job:write`
- **请求体**：同 6.2，全部可选（字段规则一致）
- **成功 `200`**：`data.job`
- **错误**：`404/40001`；`422/40002`；`403/20008`

### 6.5 岗位上下架

```
PATCH /api/v1/admin/jobs/{job_id}/status
```

- **鉴权**：Bearer · **权限点**：`job:write`
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `status` | string | 是 | `PUBLISHED` / `OFFLINE` / `ARCHIVED` |
| `reason` | string | 否 | 下架/归档原因，≤ 200，写入审计 |

- **成功 `200`**：`data.job`
- **错误**：`404/40001`；`409/40004` 状态迁移非法（如 `ARCHIVED → PUBLISHED` 需先 `DRAFT`）；`403/20008`

### 6.6 删除岗位

```
DELETE /api/v1/admin/jobs/{job_id}
```

- **鉴权**：Bearer · **权限点**：`job:write`
- **成功 `204`**（软删除，已生成的报告引用保留快照）
- **错误**：`404/40001`；`403/20008`

### 6.7 批量导入岗位

```
POST /api/v1/admin/jobs/imports
```

- **鉴权**：Bearer · **权限点**：`job:write` · **请求头**：`Idempotency-Key`（必需）
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `file_object_key` | string | 是 | 预签名上传的 JSON 文件对象键（单个 ≤ 10 MB） |
| `mode` | string | 是 | `INSERT_ONLY`（遇重复跳过）/ `UPSERT`（按 `title+company_name+city` 覆盖） |
| `dry_run` | bool | 否 | true 时只校验不落库，默认 false |

- **成功 `200`**（`dry_run=true`）

```json
{ "code": 0, "message": "ok", "data": { "validation": { "total": 120, "valid": 118, "invalid": 2, "errors": [ { "row": 37, "field": "salary_min", "message": "必须小于等于 salary_max" } ] } }, "request_id": "...", "server_time": "..." }
```

- **成功 `202`**（`dry_run=false`）：`data = {import_id, status: "PENDING", poll_url: "/api/v1/admin/jobs/imports/{import_id}"}`
- **错误**：`422/90007` 文件结构错误（非数组/缺列）；`429/10004` 导入频率超限

### 6.8 查询导入结果

```
GET /api/v1/admin/jobs/imports/{import_id}
```

- **鉴权**：Bearer · **权限点**：`job:read`
- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "import": { "import_id": "0193...", "status": "SUCCEEDED", "mode": "UPSERT", "total": 120, "succeeded": 118, "failed": 2, "errors": [ { "row": 37, "code": "40002", "message": "薪资区间非法" } ], "created_at": "2026-11-01T17:00:00+08:00", "finished_at": "2026-11-01T17:02:00+08:00" } }, "request_id": "...", "server_time": "..." }
```

- **错误**：`404/10002`

---

## 7 平台内容审核（`/api/v1/admin/moderation`）

### 7.0 定位与审核模型（实现说明）

- **平台不提供审核算力，审核以人工复核为主。** 自动层仅保留本地规则（敏感词、PII、外链数量），
  且始终同步执行；模型审核只在发帖人自己配置 BYOK 时才会追加，模型超时/失败/解析失败都会降级回规则结论，
  不阻断发帖，也不参与放行决策。
- 规则命中 `flag` 的内容以 `PENDING` 入库，只能由管理员通过本章接口放行或驳回/下架；
  规则命中 `block` 的内容不落库（留痕仍写入 `moderation_records`），无需人工处理。
- **权限**：`require_admin`，即 `SCHOOL_ADMIN` 或 `SUPER_ADMIN`。
  - `SCHOOL_ADMIN` 仅能查看/处置**作者本校**的帖子与评论；账号未绑定合法学校一律拒绝；
  - `SUPER_ADMIN` 可查看全部，并可按 `school_code` 筛选；
  - 跨校访问统一返回 `403 / 20008`，不暴露他人内容是否存在。
- **作者可见性**：作者的 `PENDING` / `REMOVED` 内容在社区接口中仍然返回本人，
  并附带 `review`（最近一次处置动作、理由、时间），不会静默消失；其他用户不可见。

### 7.1 ModerationItem（响应对象）

| 字段 | 类型 | 说明 |
|---|---|---|
| `content_type` | string | `POST` / `COMMENT` |
| `id` | string | 帖子或评论 ID |
| `title` | string | 帖子标题（评论无此字段） |
| `excerpt` | string | 命中时的**脱敏**内容摘要（来自 `moderation_records`） |
| `status` | string | `PENDING` / `PUBLISHED` / `REMOVED` |
| `author` | object | `{student_id(脱敏), nickname, school_code, school_name}` |
| `moderation` | object \| null | `{decision, reason_code, reason_text, source, model, error_kind, created_at}` |
| `created_at` | string | ISO 时间 |
| `review` | object \| null | `{action, reason, reviewed_at}`，未处置为 `null` |
| `post_id` / `post_title` | string | 仅评论返回，便于定位上下文 |

### 7.2 帖子审核队列

```
GET /api/v1/admin/moderation/posts
```

- **鉴权**：Bearer · `SCHOOL_ADMIN` / `SUPER_ADMIN`
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `status` | string | 否 | 默认 `PENDING`；可选 `PUBLISHED` / `REMOVED` |
| `reason_code` | string | 否 | 按命中原因过滤，如 `RULE_PII` / `RULE_LINK` |
| `school_code` | string | 否 | 仅 `SUPER_ADMIN` 生效 |
| `page` / `page_size` | int | 否 | 默认 1 / 20，`page_size` 上限 50 |

- **成功 `200`**：`data = {items: ModerationItem[], page, page_size, total, has_next}`，按提交时间升序（先到先审）
- **错误**：`403/20008`

### 7.3 评论审核队列

```
GET /api/v1/admin/moderation/comments
```

- Query 与响应结构同 7.2，条目额外带 `post_id` / `post_title`。

### 7.4 处置帖子

```
PATCH /api/v1/admin/moderation/posts/{post_id}
```

- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `action` | string | 是 | `APPROVE` / `REJECT` / `HIDE` |
| `reason` | string | 否 | ≤ 200；`REJECT` / `HIDE` 时必填，展示给作者并写入留痕 |

- **状态流转**

| 动作 | 允许的当前状态 | 目标状态 | 语义 |
|---|---|---|---|
| `APPROVE` | `PENDING`（`PUBLISHED` 幂等） | `PUBLISHED` | 通过 |
| `REJECT` | `PENDING`（`REMOVED` 幂等） | `REMOVED` | 驳回 |
| `HIDE` | `PUBLISHED`（`REMOVED` 幂等） | `REMOVED` | 下架 |

- **成功 `200`**：`data` = 更新后的 `ModerationItem`
- **幂等**：已处于目标状态时返回 200，不新增 `moderation_actions` 留痕
- **错误**：`404/80001` 帖子不存在；`409/80008` 当前状态不允许该处置；`422/10001` 理由缺失；`403/20008`

### 7.5 处置评论

```
PATCH /api/v1/admin/moderation/comments/{comment_id}
```

- 请求体、状态流转与错误同 7.4；`404/80002` 表示评论不存在。
- 通过待审评论时帖子 `reply_count + 1`；下架已发布评论时 `reply_count - 1`（不低于 0）。

### 7.6 原始审核记录与处置留痕

```
GET /api/v1/admin/moderation/records
GET /api/v1/admin/moderation/actions
```

- **records**：自动审核原始留痕（`moderation_records`），Query：`content_type`（`POST`/`COMMENT`）、
  `content_id`、`decision`（`allow`/`flag`/`block`）、`page`、`page_size`；
  返回 `id / content_type / content_id / decision / reason_code / reason_text / source / model /
  error_kind / latency_ms / excerpt / content_hash / author / created_at`。
- **actions**：人工处置留痕（`moderation_actions`），Query：`content_type`、`content_id`、
  `action`（`APPROVE`/`REJECT`/`HIDE`）、`page`、`page_size`；
  返回 `id / content_type / content_id / action / old_status / new_status / reason / school_code /
  actor / author / created_at`。
- 两接口均按学校隔离：`SCHOOL_ADMIN` 只能查到本校作者/本校留痕。
- **错误**：`403/20008`

---

## 8 系统配置（`/api/v1/admin/configs`）

### 8.1 配置列表

```
GET /api/v1/admin/configs
```

- **鉴权**：Bearer · **权限点**：`config:read`
- **Query**：`q`（键或描述模糊匹配）、`page`、`page_size`（默认 100）
- **成功 `200`**：`data.items`（SystemConfig[]）
- **错误**：`403/20008`

### 8.2 配置详情

```
GET /api/v1/admin/configs/{key}
```

- **鉴权**：Bearer · **权限点**：`config:read`
- **成功 `200`**：`data.config`（SystemConfig）
- **错误**：`404/90005`

### 8.3 修改配置

```
PUT /api/v1/admin/configs/{key}
```

- **鉴权**：Bearer · **权限点**：`config:write` · **请求头**：`X-Confirm-Token`（必需）
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `value` | any | 是 | 必须与 `value_type` 匹配：`INT` 需整数、`BOOL` 需布尔、`JSON` 需对象 |
| `description` | string | 否 | 更新用途说明 |

- **成功 `200`**：`data.config`
- **错误**：`404/90005`；`403/90006` 只读项；`422/10001` 类型不匹配；`403/20008`

---

## 9 审计日志（`/api/v1/admin/audit-logs`）

### 9.1 审计日志查询

```
GET /api/v1/admin/audit-logs
```

- **鉴权**：Bearer · **权限点**：`audit:read`
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `admin_id` | string | 否 | 操作人 |
| `action` | string | 否 | 如 `USER.DELETE` |
| `target_type` / `target_id` | string | 否 | 操作对象 |
| `from` / `to` | string | 否 | `YYYY-MM-DD`，闭区间 |
| `page` / `page_size` | int | 否 | 通用约定，`page_size` 上限 100 |
| `sort` | string | 否 | 仅支持 `-created_at` |

- **成功 `200`**：`data.items`（AuditLog[]）
- **错误**：`403/20008`；`422/10001` 时间区间倒挂
- **约束**：日志**只读**，无删除/修改接口；保留 ≥ 180 天。

---

## 10 数据统计看板（`/api/v1/admin/stats`）

> 所有统计默认按 Asia/Shanghai 自然日聚合；数据延迟 ≤ 5 分钟（缓存 TTL），响应带 `data.cached_at`。
> 区间参数统一 `range` ∈ `7d` / `30d` / `90d`，默认 `7d`。

### 10.1 总览

```
GET /api/v1/admin/stats/overview
```

- **鉴权**：Bearer · **权限点**：`stats:read`
- **成功 `200`**：`data.overview`（StatsOverview）+ `data.cached_at`
- **错误**：`403/20008`

### 10.2 用户趋势

```
GET /api/v1/admin/stats/users
```

- **鉴权**：Bearer · **权限点**：`stats:read`
- **Query**：`range`
- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "points": [ { "date": "2026-10-26", "new_users": 128, "active_users": 640, "report_users": 96 } ], "cached_at": "..." }, "request_id": "...", "server_time": "..." }
```

- **错误**：`422/10001` 非法 range；`403/20008`

### 10.3 岗位缺口统计

```
GET /api/v1/admin/stats/jobs
```

- **鉴权**：Bearer · **权限点**：`stats:read`
- **Query**：`range`
- **成功 `200`**：`data = { top_industries: [{industry_code, industry_name, job_count, gap_total}], gap_top_jobs: [{job_id, title, company_name, gap_count, competition_index}], city_distribution: [{city, job_count}] }`
- **错误**：`403/20008`

### 10.4 社区统计

```
GET /api/v1/admin/stats/community
```

- **鉴权**：Bearer · **权限点**：`stats:read`
- **Query**：`range`
- **成功 `200`**：`data = { new_posts, new_comments, new_likes, report_tickets, pending_total, points: [{date, new_posts, new_comments}] }`
- **错误**：`403/20008`

### 10.5 AI 使用统计

```
GET /api/v1/admin/stats/ai
```

- **鉴权**：Bearer · **权限点**：`stats:read`
- **Query**：`range`
- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "report_tasks": 412, "resume_tasks": 288, "learning_tasks": 96, "success_rate": 0.972, "p95_latency_ms": 18400, "token_cost_cny": 86.4 }, "request_id": "...", "server_time": "..." }
```

- **错误**：`403/20008`

---

## 11 管理端错误速查

| 场景 | HTTP | code |
|---|---|---|
| 用户令牌访问管理端 | 403 | 20009 |
| 角色/权限点不足 | 403 | 20008 |
| 缺少或过期 `X-Confirm-Token` | 403 | 20008 |
| 管理员账号不存在 | 404 | 90001 |
| 用户名重复 | 409 | 90002 |
| 自删 / 降级最后一个超管 | 409 | 90003 |
| 审核任务不存在 / 已审核 | 404 / 409 | 90004 |
| 配置只读 | 403 | 90006 |
| 导入文件结构错误 | 422 | 90007 |
| 动作与内容类型不匹配 | 422 | 90008 |
| 用户不存在 | 404 | 30002 |
| 岗位不存在 | 404 | 40001 |
| 通用校验失败 | 422 | 10001 |

## 12 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0-draft | 2026-11-01 | 初稿：8 个分组共 39 个接口，含 RBAC 权限矩阵与二次确认机制 |

