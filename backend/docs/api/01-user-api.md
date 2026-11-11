# 01 · 用户端接口契约（面向高校毕业生）

> 契约版本：**v1.0-draft**（2026-11-01）· 产出者：backend-ai
> 依赖：[00-conventions.md](./00-conventions.md) 中的信封、错误码、鉴权、限流、校验规则，本文不重复定义。
> 鉴权：除标注「无」或「可选」的接口外，均需 `Authorization: Bearer <access_token>`。

**接口总览**

| 分组 | 前缀 | 数量 |
|---|---|---|
| 认证 | `/api/v1/auth` | 6 |
| 个人资料 | `/api/v1/users/me` | 14 |
| 岗位缺口 | `/api/v1/jobs`、`/api/v1/dictionaries` | 6 |
| 求职报告 | `/api/v1/reports` | 4 |
| 简历 | `/api/v1/resumes`、`/api/v1/resume-templates` | 9 |
| 学习匹配 | `/api/v1/learning` | 5 |
| 交流社区 | `/api/v1/community` | 11 |
| 通用 | `/api/v1/uploads`、`/api/v1/health` | 2 |
| **合计** | | **57** |

---

## 1 数据模型（响应对象）

以下模型为各接口 `data` 中的对象定义，字段为**全量**，接口只引用不重复罗列。

### 1.1 UserProfile

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID v7 |
| `phone` | string | 脱敏 `138****1234` |
| `email` | string \| null | 脱敏 `a***@example.com` |
| `nickname` | string | 2–20 字符 |
| `avatar_url` | string \| null | 带签名 URL，24 h 有效 |
| `real_name` | string \| null | 本人可见明文 |
| `gender` | string | `MALE` / `FEMALE` / `UNDISCLOSED` |
| `school` | string \| null | 学校名，**由注册邀请码决定、只读**：取 `users.school_code` 映射的三校中文名；`school_code` 为空时才回退历史 `student_profiles.school`（该列仅作兜底） |
| `school_code` | string \| null | `SUFE` / `BUPT` / `WHUT`，注册时由邀请码写入，客户端不可修改 |
| `major` | string \| null | 专业名称 |
| `degree` | string \| null | `ASSOCIATE` / `BACHELOR` / `MASTER` / `DOCTOR` |
| `graduation_year` | int \| null | 2000–2035 |
| `city` | string \| null | 意向城市 |
| `target_industries` | string[] | 行业 code，≤ 3 |
| `target_job_titles` | string[] | ≤ 3 |
| `skills` | object[] | `[{name, level}]`，`level` ∈ `BEGINNER`/`INTERMEDIATE`/`ADVANCED` |
| `profile_completeness` | int | 0–100，资料完整度 |
| `checked_in_today` | bool | 今日（`Asia/Shanghai` 自然日）是否已签到；来自 `quota_check_ins`，个人中心签到按钮据此初始化为「今日已签到」并禁用 |
| `status` | string | `ACTIVE` / `DISABLED` / `DEACTIVATED` |
| `created_at` / `updated_at` | string | RFC 3339 |

### 1.2 Education（教育经历）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `school` | string | 1–64 字符 |
| `major` | string | 1–64 |
| `degree` | string | 同 `UserProfile.degree` |
| `start_date` | string | `YYYY-MM-DD` |
| `end_date` | string \| null | `is_current=true` 时为 null |
| `is_current` | bool | 是否在读 |
| `gpa` | number \| null | 0–5，1 位小数 |
| `description` | string \| null | ≤ 200 字 |
| `created_at` / `updated_at` | string | RFC 3339 |

### 1.3 ProjectExperience（项目经验）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `name` | string | 1–64 |
| `role` | string | 承担角色，如「后端开发」 |
| `start_date` / `end_date` | string | `end_date` 可为 null（进行中） |
| `description` | string \| null | ≤ 1000 字 |
| `tech_stack` | string[] | ≤ 20 项 |
| `highlights` | string[] | 成果要点，≤ 5 条，每条 ≤ 100 字 |
| `link` | string \| null | 作品/仓库 URL，仅 http(s) |
| `created_at` / `updated_at` | string | RFC 3339 |

### 1.4 Job（岗位）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `title` | string | 岗位名称 |
| `company_name` | string | 企业名称 |
| `industry_code` / `industry_name` | string | 行业字典 |
| `city` | string | 工作城市 |
| `salary_min` / `salary_max` | int | 元/月 |
| `education_required` | string | `ASSOCIATE` / `BACHELOR` / `MASTER` / `DOCTOR` / `UNLIMITED` |
| `majors` | string[] | 对口专业 |
| `skills` | object[] | `[{code, name, required_level}]` |
| `headcount` | int | 招聘人数（需求侧） |
| `gap_count` | int | 当前缺口人数（见 §4.3 口径） |
| `competition_index` | number | 投递/需求，保留 2 位 |
| `source` | string | 数据来源标识 |
| `description` | string | 岗位职责 |
| `requirements` | string | 任职要求 |
| `status` | string | `PUBLISHED` / `OFFLINE`（用户端只会看到 `PUBLISHED`） |
| `published_at` | string | RFC 3339 |
| `created_at` / `updated_at` | string | RFC 3339 |

### 1.5 JobGap（岗位缺口分析）

| 字段 | 类型 | 说明 |
|---|---|---|
| `job_id` | string | 关联岗位 |
| `headcount` | int | 需求人数 |
| `applicants_30d` | int | 近 30 天有效投递数 |
| `gap_count` | int | `max(headcount - 已录用数, 0)` |
| `gap_ratio` | number | `gap_count / headcount`，0–1 |
| `competition_index` | number | `applicants_30d / headcount` |
| `matched_skills` | string[] | 用户已具备且岗位要求的技能 code |
| `missing_skills` | string[] | 岗位要求但用户缺失的技能 code（按优先级排序） |
| `salary_stats` | object | `{min, p50, max}`，同城同岗位样本 |
| `trend` | object[] | 近 6 个月 `[{month: "2026-06", gap_count}]` |
| `updated_at` | string | RFC 3339 |

> `matched_skills` / `missing_skills` 依赖用户资料；未登录或未填技能时返回空数组。

### 1.6 Report（求职报告）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `status` | string | `PENDING` / `RUNNING` / `SUCCEEDED` / `FAILED` / `CANCELED` |
| `target_job_id` | string \| null | 目标岗位，可为空（按专业泛化） |
| `target_job_title` | string | 目标岗位名称 |
| `content` | object \| null | 成功时非空，结构见下 |
| `model` | string | 生成模型标识，如 `deepseek-chat@v3` |
| `generated_by` | string | **统一标识**：`model`（真实模型或预生成）/ `template`（规则模板兜底） |
| `is_placeholder` | bool | **统一标识**：`true` 表示内容为模板生成，前端必须展示“模板生成”提示 |
| `generator` | object | 内部追溯：`{mode, source, degraded, degrade_reason}`；`mode` 保留原始生成方式 |
| `error` | object \| null | `{code, message, retryable}` |
| `generated_at` | string \| null | |
| `expires_at` | string | 生成后 30 天过期，过期后仅保留摘要 |
| `created_at` | string | |

`content` 结构：

```json
{
  "summary": "面向计算机专业应届生的求职定位摘要，200 字以内",
  "match_score": 78,
  "dimensions": [
    { "name": "专业技能", "score": 82, "comment": "后端开发栈匹配度高" },
    { "name": "项目经历", "score": 70, "comment": "缺少生产环境经验" }
  ],
  "skill_gaps": [
    { "skill_code": "SK_DOCKER", "skill_name": "Docker", "required_level": "INTERMEDIATE", "user_level": "BEGINNER", "priority": "HIGH" }
  ],
  "recommended_jobs": [
    { "job_id": "0193...", "title": "后端开发工程师", "company_name": "某科技", "city": "杭州", "match_reason": "技能命中 5/7" }
  ],
  "action_plan": [
    { "phase": "第 1–2 周", "actions": ["补齐 Docker 与 CI/CD 实操", "重写简历中的项目量化指标"] }
  ],
  "salary_insight": { "city": "杭州", "min": 8000, "p50": 12000, "max": 18000, "sample_size": 312 },
  "risk_notes": ["目标岗位竞争指数 3.4，建议同时投递第二志愿"]
}
```

### 1.7 Resume（简历）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `title` | string | 简历名称，1–50 |
| `template_id` | string | 模板 ID |
| `status` | string | `DRAFT` / `GENERATED` / `EXPORTED` |
| `version` | int | 乐观锁版本，从 1 起，每次 PATCH +1 |
| `content` | object | 见下 |
| `generated_at` | string \| null | |
| `created_at` / `updated_at` | string | |

`content` 结构：

```json
{
  "basics": { "name": "张三", "phone": "138****1234", "email": "a***@example.com", "city": "杭州", "github": "https://github.com/x" },
  "job_intention": { "title": "后端开发工程师", "city": "杭州", "salary_expectation": "10k-15k" },
  "educations": [ { "school": "某大学", "major": "计算机科学与技术", "degree": "BACHELOR", "start_date": "2022-09-01", "end_date": "2026-06-30" } ],
  "projects": [ { "name": "校园二手交易平台", "role": "后端开发", "start_date": "2025-03-01", "end_date": "2025-06-30", "highlights": ["FastAPI + MySQL，支撑 2000 并发"] } ],
  "skills": [ { "name": "Python", "level": "ADVANCED" } ],
  "self_evaluation": "不超过 300 字的自我评价"
}
```

### 1.8 ResumeTemplate（简历模板）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 模板 ID |
| `name` | string | 模板名 |
| `category` | string | `MODERN` / `CLASSIC` / `CREATIVE` |
| `preview_url` | string | 预览图 URL |
| `supported_sections` | string[] | `basics`/`educations`/`projects`/`skills`/`self_evaluation` |

### 1.9 LearningMatch（学习需求匹配）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `status` | string | 同 `Report.status` |
| `target_job_id` / `target_job_title` | string \| null | 目标岗位 |
| `items` | object[] | `[{skill_code, skill_name, required_level, user_level, priority, resources[]}]` |
| `resources` | object[] | `[{id, title, provider, type, duration_hours, cost, url}]`，`type` ∈ `COURSE`/`VIDEO`/`DOC`/`PROJECT` |
| `created_at` / `updated_at` | string | |

`items[].progress` 字段（PATCH 后返回）：`NOT_STARTED` / `IN_PROGRESS` / `DONE`。

### 1.10 Post（社区帖子）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `author` | object | `{id, nickname, avatar_url}` |
| `title` | string | 1–100 |
| `content` | string | 1–5000 |
| `tags` | string[] | ≤ 5 |
| `images` | string[] | ≤ 9，签名 URL |
| `status` | string | `PUBLISHED` / `PENDING` / `HIDDEN` |
| `like_count` / `comment_count` | int | |
| `liked_by_me` | bool | 未登录恒为 false |
| `created_at` / `updated_at` | string | |

### 1.11 Comment（评论）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID |
| `post_id` | string | |
| `parent_id` | string \| null | 一级评论为 null |
| `author` | object | `{id, nickname, avatar_url}` |
| `content` | string | 1–1000 |
| `status` | string | `PUBLISHED` / `HIDDEN` |
| `created_at` | string | |

---

## 2 认证（`/api/v1/auth`）

> 本节接口均无需登录；`Idempotency-Key` 非必需。所有响应不区分「账号不存在」与「密码错误」。
>
> ⚠️ **本轮实施范围已收敛**：认证只做 5 个接口（验证码、注册、登录、刷新、登出），以 [10-auth.md](./10-auth.md) 为准；本节保留全量草案（含验证码登录、找回密码），**与本文件中以下内容冲突时以 10-auth.md 为准**。

### 2.1 发送短信验证码

```
POST /api/v1/auth/verification-codes
```

- **鉴权**：无
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `phone` | string | 是 | 11 位手机号 |
| `scene` | string | 是 | `REGISTER` / `LOGIN` / `RESET_PASSWORD` |

- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "expires_in": 300, "cooldown_seconds": 60 }, "request_id": "...", "server_time": "..." }
```

- **错误**：`422/10001` 手机号格式错误；`429/10004` 60 s 内重复发送或当日超 5 条

### 2.2 用户注册

```
POST /api/v1/auth/register
```

- **鉴权**：无
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `phone` | string | 是 | 11 位手机号 |
| `code` | string | 是 | 6 位短信验证码 |
| `password` | string | 是 | 8–64 位，含字母与数字 |
| `nickname` | string | 否 | 不填则默认「同学_」+ 手机号后 4 位 |
| `agree_terms` | bool | 是 | 必须为 true，否则 422 |

- **成功 `201`**（`Location: /api/v1/users/me`）

```json
{
  "code": 0, "message": "created",
  "data": { "user": { "...": "UserProfile" }, "tokens": { "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "Bearer", "expires_in": 1800 } },
  "request_id": "...", "server_time": "..."
}
```

- **错误**：`409/30001` 手机号已注册；`422/20007` 验证码错误或过期；`422/30004` 密码不合规；`429/10004`

### 2.3 登录

```
POST /api/v1/auth/login
```

- **鉴权**：无
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `login_type` | string | 是 | `PASSWORD` / `CODE` |
| `account` | string | `PASSWORD` 时必填 | 手机号或邮箱 |
| `password` | string | `PASSWORD` 时必填 | 密码 |
| `phone` | string | `CODE` 时必填 | 手机号 |
| `code` | string | `CODE` 时必填 | 短信验证码 |

- **成功 `200`**：`data.user`（UserProfile）+ `data.tokens`（同 2.2）
- **错误**：`401/20005` 账号或密码错误；`403/20006` 账号被禁用；`422/20007` 验证码错误；`429/20010` 连续失败锁定

### 2.4 刷新令牌

```
POST /api/v1/auth/refresh
```

- **鉴权**：无（凭 refresh_token）
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `refresh_token` | string | 是 | 登录时下发的刷新令牌 |

- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "Bearer", "expires_in": 1800 }, "request_id": "...", "server_time": "..." }
```

- **错误**：`401/20004` 无效、过期、已轮换或复用（复用将导致全部会话失效）

### 2.5 退出登录

```
POST /api/v1/auth/logout
```

- **鉴权**：Bearer
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `refresh_token` | string | 是 | 待撤销的刷新令牌 |
| `logout_all` | bool | 否 | true 时撤销该用户全部会话，默认 false |

- **成功 `200`**：`data.revoked_count`（int）
- **错误**：`401/20003` 令牌过期（仍可登出，但需先刷新）

### 2.6 重置密码（忘记密码）

```
POST /api/v1/auth/password/reset
```

- **鉴权**：无
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `phone` | string | 是 | 已注册手机号 |
| `code` | string | 是 | `RESET_PASSWORD` 场景验证码 |
| `new_password` | string | 是 | 8–64 位，含字母与数字 |

- **成功 `200`**：`data.revoked_count`（该用户全部会话被撤销，需重新登录）
- **错误**：`422/20007` 验证码错误；`422/30004` 密码不合规；`404/30002` 手机号未注册（**此处允许返回 404**，因用户已在输入自己的账号）

---

## 3 个人资料（`/api/v1/users/me`）

> 本节接口全部需要 Bearer 鉴权；只能操作自己的数据，路径中不出现他人 user_id。

### 3.1 获取当前用户资料

```
GET /api/v1/users/me
```

- **请求头**：`Authorization`
- **成功 `200`**：`data.user`（UserProfile，含 `skills`）
- **错误**：`401/20003`

> **实现状态（2026-11-03）**：已实现，代码 `app/routers/users.py` + `app/dependencies/auth.py`。
> 返回 `{id, phone(脱敏), nickname, avatar_url, status, role, school_code, created_at, skills, checked_in_today, ...}`；未补齐的资料字段为默认值。
> `role` 取值为 `USER` / `SCHOOL_ADMIN` / `SUPER_ADMIN`（v0.7，2026-11-08），与登录 / 注册响应的 `data.user.role` 同源（`users.role`）；
> 前端按 `role === 'SUPER_ADMIN'` 显示超管入口，按 `role === 'SCHOOL_ADMIN'` 显示本校管理入口。
> `school_code` 取值为 `SUFE` / `BUPT` / `WHUT`，由注册邀请码决定，前端据此展示学校相关数据。
> 实际错误码：缺令牌 `401/20001`、令牌无效或会话已撤销 `401/20002`、令牌过期 `401/20003`、账号禁用 `403/20006`。

### 3.2 更新个人资料

```
PATCH /api/v1/users/me
```

- **请求头**：`Authorization`
- **请求体**（全部可选，仅传需要修改的字段；传 `null` 表示清空可空字段）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `nickname` | string | 否 | 2–20 |
| `avatar_object_key` | string | 否 | 预签名上传后的对象键 |
| `real_name` | string | 否 | ≤ 20 |
| `gender` | string | 否 | 枚举 |
| `major` | string | 否 | ≤ 64 |
| `degree` | string | 否 | 枚举 |
| `graduation_year` | int | 否 | 2000–2035 |
| `city` | string | 否 | ≤ 32；必须是内置中国城市名单中的名称（可带「市」后缀，服务端归一化为简称；非法返回 `422/10011`） |
| `target_industries` | string[] | 否 | ≤ 3，行业 code |
| `target_job_titles` | string[] | 否 | ≤ 3，每个 ≤ 32 |
| `email` | string | 否 | 需走邮箱验证流程，直接传值 → 422 |

> **学校为邀请码决定的只读属性**：`school` / `school_code` 不在可写字段内，
> 客户端传入会命中严格模式，返回 `422/10001`（字段级 `extra_forbidden`），
> 不会静默忽略。`student_profiles.school` 列保留，仅作历史数据兜底。

- **成功 `200`**：`data.user`（更新后完整 UserProfile）
- **错误**：`422/10001` 字段非法；`422/10011` 城市不在中国城市名单中；`401/20003`

### 3.3 修改密码

> 已实现（2026-11-11）。此前无该接口，本节由草案转为实现契约。

```
PUT /api/v1/users/me/password
Authorization: Bearer <access_token>
```

- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `old_password` | string | 是 | 当前密码（Argon2 校验） |
| `new_password` | string | 是 | 8–64 位，强度规则与注册一致，不得与旧密码相同 |

- **成功 `200`**

```json
{ "changed": true, "revoked_sessions": 3 }
```

成功后**吊销该用户全部会话**（含当前会话），旧 access / refresh 立即失效，客户端需用新密码重新登录。

- **错误**

| code | HTTP | 说明 |
|---|---|---|
| `30017` | 422 | 原密码不正确 |
| `30018` | 422 | 新密码不能与原密码相同 |
| `30004` | 422 | 新密码强度不达标（沿用注册规则） |
| `20001` | 401 | 未登录 / 令牌已失效 |

### 3.4 注销账号

```
DELETE /api/v1/users/me
```

- **请求头**：`Authorization`
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `password` | string | 是 | 二次确认 |
| `reason` | string | 否 | ≤ 200，流失原因（运营分析用） |

- **成功 `204`**：无响应体。账号置 `DEACTIVATED`，30 天冷静期内重新登录可自动恢复；期满物理删除。
- **错误**：`401/20005` 密码错误；`409/30005`

### 3.5 教育经历列表

```
GET /api/v1/users/me/educations
```

- **成功 `200`**：`data.items`（Education[]，按 `start_date` 降序，不分页，上限 10 条）
- **错误**：`401/20003`

### 3.6 新增教育经历

```
POST /api/v1/users/me/educations
```

- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `school` | string | 是 | 1–64 |
| `major` | string | 是 | 1–64 |
| `degree` | string | 是 | 枚举 |
| `start_date` | string | 是 | `YYYY-MM-DD` |
| `end_date` | string | 否 | `is_current=true` 时禁止传 |
| `is_current` | bool | 否 | 默认 false |
| `gpa` | number | 否 | 0–5 |
| `description` | string | 否 | ≤ 200 |

- **成功 `201`**：`data.education`（Education）
- **错误**：`422/10001` 日期倒挂或字段非法；`409/10003` 超过 10 条上限

### 3.7 更新教育经历

```
PATCH /api/v1/users/me/educations/{education_id}
```

- **路径参数**：`education_id`（string，UUID）
- **请求体**：同 3.6，全部可选
- **成功 `200`**：`data.education`
- **错误**：`404/10002` 不存在或非本人；`422/10001`

### 3.8 删除教育经历

```
DELETE /api/v1/users/me/educations/{education_id}
```

- **成功 `204`**
- **错误**：`404/10002`

### 3.9 项目经验列表

```
GET /api/v1/users/me/projects
```

- **成功 `200`**：`data.items`（ProjectExperience[]，按 `start_date` 降序，上限 20 条）
- **错误**：`401/20003`

### 3.10 新增项目经验

```
POST /api/v1/users/me/projects
```

- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 1–64 |
| `role` | string | 是 | ≤ 32 |
| `start_date` | string | 是 | `YYYY-MM-DD` |
| `end_date` | string | 否 | 可为空（进行中） |
| `description` | string | 否 | ≤ 1000 |
| `tech_stack` | string[] | 否 | ≤ 20 |
| `highlights` | string[] | 否 | ≤ 5，每条 ≤ 100 |
| `link` | string | 否 | http(s) URL |

- **成功 `201`**：`data.project`
- **错误**：`422/10001`；`409/10003` 超过 20 条

### 3.11 更新项目经验

```
PATCH /api/v1/users/me/projects/{project_id}
```

- **请求体**：同 3.10，全部可选
- **成功 `200`**：`data.project`
- **错误**：`404/10002`；`422/10001`

### 3.12 删除项目经验

```
DELETE /api/v1/users/me/projects/{project_id}
```

- **成功 `204`**
- **错误**：`404/10002`

### 3.13 覆盖式更新技能

```
PUT /api/v1/users/me/skills
```

- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `skills` | object[] | 是 | `[{name, level}]`，≤ 50，`level` ∈ `BEGINNER`/`INTERMEDIATE`/`ADVANCED` |

- **成功 `200`**：`data.skills`（写入后全量）
- **错误**：`422/10001`

### 3.14 每日签到领取简历额度

```
POST /api/v1/users/me/quota/check-in
```

- **鉴权**：必须 Bearer；无请求体，不需要 `Idempotency-Key`
- **规则**
  - 仅注册满 14 天（免费窗口结束后）开放；窗口内调用返回 `409/30015`，**不会静默加额度**。
  - `entitlement_type=UNLIMITED` 账号无需签到，返回 `409/30016`。
  - 每个自然日（`Asia/Shanghai`，固定 UTC+8）最多成功一次；同日重复调用幂等返回原记录，`already_checked_in=true` 且 `granted=0`（本轮未发放），不重复加额度。
  - 每次最多 **+3**，额度封顶 **20**：首次签到时实发 `granted = min(3, max(20 - quota_before, 0))`。18 → +2、19 → +1、已满 20 → +0（仍记录当天签到且返回成功，`capped=true`）。
- **成功 `200`**（`message` 为 `ok`）

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "check_in": {
      "check_in_id": "0193...",
      "check_in_date": "2026-11-08",
      "already_checked_in": false,
      "granted": 3,
      "quota_before": 5,
      "quota_remaining": 8,
      "quota_cap": 20,
      "capped": false
    }
  },
  "request_id": "...",
  "server_time": "..."
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `check_in_id` | string | 签到记录 UUID；同一自然日重复调用返回同一条 |
| `check_in_date` | string | `YYYY-MM-DD`，按 `Asia/Shanghai` 自然日 |
| `already_checked_in` | bool | `false` 为本次首次签到；`true` 为同日幂等重放 |
| `granted` | int | 本次**实际**发放额度：首次签到 0–3（封顶时为 0）；同日重放固定为 `0` |
| `quota_before` | int | 首次签到前简历额度（同日重放时沿用原记录） |
| `quota_remaining` | int | 签到后**实时**简历额度（重复签到时读当前值） |
| `quota_cap` | int | 固定为 `20` |
| `capped` | bool | `quota_after >= 20` 即 `true`；达上限后仍可签到，只是不再加额度 |

> `already_checked_in` 与 `granted` 的关系：首次签到 `already_checked_in=false` 且 `granted` 为本次发放的 0–3；同日重放 `already_checked_in=true` 且 `granted=0`，额度只按 `quota_remaining` 展示，不要用 `granted` 累加。
> 个人中心 `GET /api/v1/users/me` 与 `GET /api/v1/users/me/quota` 都会返回 `checked_in_today`（按 `Asia/Shanghai` 自然日查 `quota_check_ins`），前端用该字段初始化签到按钮，不需要额外的签到记录查询接口。

- **幂等与并发**：表 `quota_check_ins` 对 `(user_id, check_in_date)` 建唯一约束，同日只会落一条；MySQL 另用 `SELECT ... FOR UPDATE` 串行化同一用户事务。并发两次签到只有一个真正发放（`granted=3`），另一个返回原记录（`already_checked_in=true`、`granted=0`）。
- **追溯**：每条签到记录保存 `quota_before / quota_granted / quota_after`，可查「这 3 次是哪次签到给的」；连续签到可直接基于 `check_in_date` 计算。
- **错误**：`401/20001` 未登录；`409/30015` 免费窗口内；`409/30016` 不限额度账号

---

## 4 岗位缺口（`/api/v1/jobs`、`/api/v1/dictionaries`）

> 「岗位缺口」= 需求侧人数与近 30 天有效投递之间的差额，用于回答「哪些行业/岗位还缺人」。
> 本节 4.1–4.4 鉴权为**可选**：登录后额外返回 `gap_count` 的个人技能匹配信息，未登录返回全量公开字段。

### 4.1 岗位检索

```
GET /api/v1/jobs
```

- **鉴权**：可选
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `q` | string | 否 | 关键词，匹配岗位名/企业名/技能 |
| `industry_code` | string | 否 | 行业 code；多值用逗号分隔 |
| `city` | string | 否 | 城市；多值用逗号分隔 |
| `education_required` | string | 否 | 枚举，`UNLIMITED` 表示不限 |
| `salary_min` / `salary_max` | int | 否 | 期望薪资区间，单位元/月 |
| `major` | string | 否 | 专业名称，命中岗位对口专业 |
| `skill` | string | 否 | 技能 code，可重复传 |
| `gap_only` | bool | 否 | true 仅返回 `gap_count > 0` 的岗位 |
| `sort` | string | 否 | `published_at`（默认，降序）/`-salary_max`/`gap_count`/`competition_index` |
| `page` / `page_size` | int | 否 | 见通用约定 §4 |

- **成功 `200`**

```json
{
  "code": 0, "message": "ok",
  "data": { "items": [ { "...": "Job" } ], "page": 1, "page_size": 20, "total": 312, "has_next": true },
  "request_id": "...", "server_time": "..."
}
```

- **错误**：`422/40002` 检索条件非法（如 `salary_min > salary_max`、枚举不存在）

### 4.2 岗位详情

```
GET /api/v1/jobs/{job_id}
```

- **鉴权**：可选
- **路径参数**：`job_id`（string，UUID）
- **成功 `200`**：`data.job`（Job）
- **错误**：`404/40001` 不存在或已下架（统一 404，防枚举未发布岗位）

### 4.3 岗位缺口分析

```
GET /api/v1/jobs/{job_id}/gap
```

- **鉴权**：可选
- **路径参数**：`job_id`
- **成功 `200`**：`data.gap`（JobGap）

```json
{
  "code": 0, "message": "ok",
  "data": { "gap": {
    "job_id": "0193...", "headcount": 12, "applicants_30d": 41,
    "gap_count": 9, "gap_ratio": 0.75, "competition_index": 3.42,
    "matched_skills": ["SK_PYTHON", "SK_FASTAPI"],
    "missing_skills": ["SK_DOCKER", "SK_K8S"],
    "salary_stats": { "min": 9000, "p50": 12000, "max": 16000 },
    "trend": [ { "month": "2026-06", "gap_count": 14 }, { "month": "2026-07", "gap_count": 11 } ],
    "updated_at": "2026-11-01T12:00:00+08:00"
  } },
  "request_id": "...", "server_time": "..."
}
```

- **口径**：`applicants_30d` 只统计「投递后 30 天内进入过流程」的有效投递；`competition_index > 2` 视为竞争激烈，报告中会给出 `risk_notes`。
- **错误**：`404/40001`

### 4.4 个性化岗位推荐

```
GET /api/v1/jobs/recommendations
```

- **鉴权**：必需
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `limit` | int | 否 | 1–20，默认 10 |
| `refresh` | bool | 否 | true 忽略缓存重算 |

- **成功 `200`**：`data.items`（Job[]，按匹配度降序）+ `data.match_reasons`（`{job_id: "技能命中 5/7"}`）
- **错误**：`422/30003` 资料不足（缺专业或技能）；`401/20003`

### 4.5 行业字典

```
GET /api/v1/dictionaries/industries
```

- **鉴权**：无
- **成功 `200`**：`data.items`（`[{code, name, parent_code}]`）
- **错误**：无业务错误（5xx 除外）

### 4.6 技能字典

```
GET /api/v1/dictionaries/skills
```

- **鉴权**：无
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `q` | string | 否 | 前缀/模糊匹配，≤ 32 |
| `limit` | int | 否 | 1–100，默认 20 |

- **成功 `200`**：`data.items`（`[{code, name, category}]`）
- **错误**：`422/10001`

---

## 5 求职报告（`/api/v1/reports`）

> 报告为 AI 异步生成物，`POST` 返回 202，需轮询详情。生成前校验资料完整度，规则见 5.1。

### 5.1 创建求职报告生成任务

```
POST /api/v1/reports
```

- **鉴权**：必需
- **请求头**：`Authorization`、`Content-Type`、**`Idempotency-Key`（必填）**
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `target_job_id` | string | 否 | 目标岗位 ID，与 `target_job_title` 二选一 |
| `target_job_title` | string | 否 | 目标岗位名称，≤ 32 |
| `focus` | string[] | 否 | 关注维度：`SKILL_GAP`/`SALARY`/`INTERVIEW`/`LEARNING`/`CITY`，默认全部 |

- **成功 `202`**

```json
{
  "code": 0, "message": "accepted",
  "data": { "task_id": "0193...", "report_id": "0193...", "status": "PENDING", "poll_after_seconds": 2, "poll_url": "/api/v1/reports/0193..." },
  "request_id": "...", "server_time": "..."
}
```

- **错误**：`422/50004` 资料不足（需 ≥ 1 条教育经历 + ≥ 1 条项目经历）；`409/50002` 同目标已有生成中任务；`429/50005` 当日 5 次已用完；`409/10005` 幂等键冲突

### 5.2 我的报告列表

```
GET /api/v1/reports
```

- **鉴权**：必需
- **Query 参数**：`status`（可选，枚举）、`page`、`page_size`、`sort`（默认 `-created_at`）
- **成功 `200`**：`data.items`（摘要对象）

```json
{ "id": "0193...", "status": "SUCCEEDED", "target_job_title": "后端开发工程师", "match_score": 78, "generated_by": "template", "is_placeholder": true, "generated_at": "2026-11-01T17:40:00+08:00", "created_at": "2026-11-01T17:30:00+08:00" }
```

> 列表摘要与详情使用同一套 `generated_by` / `is_placeholder` 口径。
> `generated_by=template` 或 `is_placeholder=true` 时，前端必须明确标注“模板生成”，不能让学生误以为调用了模型。

- **错误**：`401/20003`

### 5.3 报告详情（含轮询）

```
GET /api/v1/reports/{report_id}
```

- **鉴权**：必需
- **路径参数**：`report_id`
- **成功 `200`**

生成中：

```json
{ "code": 0, "message": "ok", "data": { "report": { "id": "0193...", "status": "RUNNING", "content": null, "error": null } }, "request_id": "...", "server_time": "..." }
```

完成后：`data.report` 为完整 Report（含 `content`，结构见 §1.6）。

- **错误**：`404/50001` 不存在或非本人；`401/20003`

### 5.3.1 导出求职报告 PDF

```
GET /api/v1/reports/{report_id}/files/pdf
```

- **鉴权**：必需，仅报告所属用户可下载
- **成功 `200`**：`application/pdf`，`Content-Disposition: attachment; filename="report.pdf"`；
  响应不包统一信封（与简历 PDF 下载一致）
- **生成方式**：复用简历的 xelatex 链路（同一编译器、CJK 字体、超时与错误码），
  文件缓存在 `backend/storage/reports/{report_id}/report.pdf`，后续请求直接复用
- **错误**：
  - `404/50001` 不存在或非本人
  - `409/50002` 报告仍在生成中
  - `503/50003` 报告未成功生成、LaTeX 编译器缺失、编译失败或超时（返回可读文案）

### 5.4 删除报告

```
DELETE /api/v1/reports/{report_id}
```

- **鉴权**：必需
- **成功 `204`**
- **错误**：`404/50001`；`409/10003` 任务执行中不可删除

---

## 6 简历（`/api/v1/resumes`、`/api/v1/resume-templates`）

### 6.1 智能生成简历

```
POST /api/v1/resumes
```

- **鉴权**：必需
- **请求头**：`Authorization`、**`Idempotency-Key`（必填）**
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | 是 | 1–50，如「后端开发-2026 届」 |
| `template_id` | string | 是 | 见 6.9 |
| `target_job_id` | string | 否 | 针对该岗位定制 |
| `style` | string | 否 | `CONCISE`（默认）/`DETAILED`/`STAR` |

- **成功 `202`**

```json
{ "code": 0, "message": "accepted", "data": { "task_id": "0193...", "resume_id": "0193...", "status": "PENDING", "poll_after_seconds": 2, "poll_url": "/api/v1/resumes/0193..." }, "request_id": "...", "server_time": "..." }
```

- **错误**：`422/30003` 资料不足；`404/60003` 模板不存在；`429/60005`；`503/60002`

### 6.2 我的简历列表

```
GET /api/v1/resumes
```

- **鉴权**：必需
- **Query**：`page`、`page_size`、`sort`（默认 `-updated_at`）
- **成功 `200`**：`data.items`（`[{id, title, template_id, status, version, updated_at}]`，不含 `content`）
- **错误**：`401/20003`

### 6.3 简历详情

```
GET /api/v1/resumes/{resume_id}
```

- **鉴权**：必需
- **成功 `200`**：`data.resume`（Resume，含 `content`）
- **错误**：`404/60001`；`401/20003`

### 6.4 编辑简历（草稿保存）

```
PATCH /api/v1/resumes/{resume_id}
```

- **鉴权**：必需
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | 否 | 1–50 |
| `content` | object | 否 | 全量替换，结构见 §1.7 |
| `version` | int | 是 | 客户端持有的当前版本，用于乐观锁 |

- **成功 `200`**：`data.resume`（`version` 已 +1）
- **错误**：`409/60004` 版本冲突（响应 `data.current_version` 供前端刷新）；`422/10001` 内容结构非法

### 6.5 重新生成简历

```
POST /api/v1/resumes/{resume_id}/regenerations
```

- **鉴权**：必需
- **请求头**：**`Idempotency-Key`（必填）**
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `instructions` | string | 否 | 补充要求，≤ 200，如「突出后端性能优化经历」 |

- **成功 `202`**：`{task_id, resume_id, status, poll_after_seconds, poll_url}`
- **错误**：`404/60001`；`429/60005`；`409/60006` 同简历已有生成/导出任务

### 6.6 导出简历 PDF

```
POST /api/v1/resumes/{resume_id}/exports
```

- **鉴权**：必需
- **请求头**：**`Idempotency-Key`（必填）**
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `format` | string | 是 | 目前仅 `PDF` |

- **成功 `202`**：`{task_id, export_id, status: "PENDING", poll_url: "/api/v1/resumes/{resume_id}/exports/{export_id}"}`
- **错误**：`404/60001`；`409/60006`；`429/10004`

### 6.7 查询导出任务

```
GET /api/v1/resumes/{resume_id}/exports/{export_id}
```

- **鉴权**：必需
- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "export": { "export_id": "0193...", "status": "SUCCEEDED", "download_url": "https://cdn.../x.pdf?sign=...", "expires_at": "2026-11-08T17:40:00+08:00", "file_size": 128000 } }, "request_id": "...", "server_time": "..." }
```

- **错误**：`404/60001`（简历或导出任务不存在）；`503/60002` 渲染失败（`retryable=true` 可重试）

### 6.8 删除简历

```
DELETE /api/v1/resumes/{resume_id}
```

- **鉴权**：必需
- **成功 `204`**
- **错误**：`404/60001`；`409/10003` 导出中

### 6.9 简历模板列表

```
GET /api/v1/resume-templates
```

- **鉴权**：可选
- **Query**：`category`（可选，枚举）
- **成功 `200`**：`data.items`（ResumeTemplate[]）
- **错误**：`422/10001`

---

## 7 学习需求匹配（`/api/v1/learning`）

### 7.1 生成学习匹配任务

```
POST /api/v1/learning/matches
```

- **鉴权**：必需
- **请求头**：`Authorization`、**`Idempotency-Key`（必填）**
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `job_id` | string | 否 | 目标岗位；不传则取最近一份报告的目标岗位 |
| `skill_codes` | string[] | 否 | 指定要匹配的技能缺口，≤ 10；不传则自动从报告中提取 |

- **成功 `202`**：`{task_id, match_id, status, poll_after_seconds, poll_url}`
- **错误**：`422/70002` 无技能缺口可匹配；`409/70003` 已有生成中任务；`404/40001` 岗位不存在；`429/10004`

### 7.2 我的学习匹配列表

```
GET /api/v1/learning/matches
```

- **鉴权**：必需
- **Query**：`page`、`page_size`、`sort`（默认 `-created_at`）
- **成功 `200`**：`data.items`（`[{id, status, target_job_title, item_count, done_count, created_at}]`）
- **错误**：`401/20003`

### 7.3 学习匹配详情

```
GET /api/v1/learning/matches/{match_id}
```

- **鉴权**：必需
- **成功 `200`**：`data.match`（LearningMatch，含每个技能的 `progress`）
- **错误**：`404/70001`

### 7.4 更新学习进度

```
PATCH /api/v1/learning/matches/{match_id}
```

- **鉴权**：必需
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `progress` | object[] | 是 | `[{skill_code, status}]`，`status` ∈ `NOT_STARTED`/`IN_PROGRESS`/`DONE` |

- **成功 `200`**：`data.match`（更新后的 LearningMatch）
- **错误**：`404/70001`；`422/10001`（技能不在该匹配中）

### 7.5 学习资源详情

```
GET /api/v1/learning/resources/{resource_id}
```

- **鉴权**：可选
- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "resource": { "id": "0193...", "title": "Docker 入门实战", "provider": "某公开课", "type": "COURSE", "duration_hours": 6.5, "cost": 0, "url": "https://...", "level": "BEGINNER", "description": "..." } }, "request_id": "...", "server_time": "..." }
```

- **错误**：`404/10002`

---

## 8 交流社区（`/api/v1/community`）

> 发帖与评论先经机器审核（敏感词、外链频次）。命中 → 422/80003 直接拒绝；疑似内容进入 `PENDING`，由管理端人工复核。
> 作者可编辑/删除自己的内容；被下架（`HIDDEN`）的内容只能查看，不能互动。

### 8.1 帖子列表

```
GET /api/v1/community/posts
```

- **鉴权**：可选（登录后按用户返回 `likedByMe`，未登录恒为 `false`）
- **Query 参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `q` | string | 否 | 标题与正文关键词 |
| `tag` | string | 否 | 单个标签 |
| `author_id` | string | 否 | 按作者过滤 |
| `sort` | string | 否 | `-created_at`（默认）/`-like_count`/`-comment_count` |
| `page` / `page_size` | int | 否 | 通用约定 |

- **成功 `200`**：`data.items`（Post[]，仅 `PUBLISHED`）
- **错误**：`422/10001`

### 8.2 发帖

```
POST /api/v1/community/posts
```

- **鉴权**：必需
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | 是 | 1–100 |
| `content` | string | 是 | 1–5000，纯文本，换行保留 |
| `tags` | string[] | 否 | ≤ 5，每个 ≤ 16 |
| `image_object_keys` | string[] | 否 | ≤ 9，预签名上传后的对象键 |

- **成功 `201`**：`data.post`（Post）。若进入人工复核，`status=PENDING`，同样返回 201。
- **错误**：`422/80003` 命中违规词；`429/80007` 频率超限；`422/10001`

### 8.3 帖子详情

```
GET /api/v1/community/posts/{post_id}
```

- **鉴权**：可选
- **成功 `200`**：`data.post`（Post；同时异步累加浏览量，不改变响应字段）
- **错误**：`404/80001`（含 `HIDDEN` 帖子对非作者）

### 8.4 编辑帖子

```
PATCH /api/v1/community/posts/{post_id}
```

- **鉴权**：必需（仅作者）
- **请求体**：`title`、`content`、`tags` 均可选，规则同 8.2
- **成功 `200`**：`data.post`
- **错误**：`403/80005` 非作者；`403/80006` 已下架；`404/80001`

### 8.5 删除帖子

```
DELETE /api/v1/community/posts/{post_id}
```

- **鉴权**：必需（仅作者）
- **成功 `204`**
- **错误**：`403/80005`；`404/80001`

### 8.6 点赞

```
PUT /api/v1/community/posts/{post_id}/like
```

- **鉴权**：必需
- **成功 `200`**：`data = { "postId": "…", "liked": true, "likes": 42 }`（**幂等**：重复点赞返回同样的 200，不报错）
- **错误**：`404/80001`；`403/80006`

### 8.7 取消点赞

```
DELETE /api/v1/community/posts/{post_id}/like
```

- **鉴权**：必需
- **成功 `200`**：`data = { "postId": "…", "liked": false, "likes": 41 }`（幂等）
- **错误**：`404/80001`

### 8.8 评论列表

```
GET /api/v1/community/posts/{post_id}/comments
```

- **鉴权**：可选
- **Query**：`page`、`page_size`、`sort`（默认 `created_at` 升序）
- **成功 `200`**：`data.items`（Comment[]，扁平结构，`parent_id` 表达层级，前端自行组装）
- **错误**：`404/80001`

### 8.9 发表评论

```
POST /api/v1/community/posts/{post_id}/comments
```

- **鉴权**：必需
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `content` | string | 是 | 1–1000 |
| `parent_id` | string | 否 | 回复某条一级评论；层级最深 2 层 |

- **成功 `201`**：`data.comment`
- **错误**：`404/80001`；`404/80002` 父评论不存在；`422/80003`；`429/80007`

### 8.10 删除评论

```
DELETE /api/v1/community/comments/{comment_id}
```

- **鉴权**：必需（评论作者或帖子作者）
- **成功 `204`**
- **错误**：`403/80005`；`404/80002`

### 8.11 举报帖子

```
POST /api/v1/community/posts/{post_id}/reports
```

- **鉴权**：必需
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `reason` | string | 是 | `SPAM` / `ABUSE` / `ILLEGAL` / `MISINFORMATION` / `OTHER` |
| `detail` | string | 否 | ≤ 200，补充说明 |

- **成功 `201`**：`data.report = {id, status: "PENDING", created_at}`
- **错误**：`409/80004` 该用户已举报过同一帖子；`404/80001`

---

## 9 通用接口

### 9.1 申请文件上传预签名

```
POST /api/v1/uploads/presignings
```

- **鉴权**：必需
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `purpose` | string | 是 | `AVATAR` / `POST_IMAGE` / `RESUME_ATTACHMENT` |
| `filename` | string | 是 | 原始文件名，≤ 128 |
| `content_type` | string | 是 | 按 purpose 白名单校验 |
| `size` | int | 是 | 字节数，按 purpose 上限校验 |

- **成功 `200`**

```json
{ "code": 0, "message": "ok", "data": { "upload_url": "https://oss...?sign=...", "method": "PUT", "headers": { "Content-Type": "image/png" }, "object_key": "avatars/0193...png", "expires_at": "2026-11-01T17:45:00+08:00" }, "request_id": "...", "server_time": "..." }
```

- **错误**：`422/10001` 类型/大小不符；`429/10004`

### 9.2 健康检查

```
GET /api/v1/health
```

- **鉴权**：无
- **成功 `200`**：`data = { "status": "ok", "version": "0.1.0", "checks": {"database": "ok", "ai_gateway": "ok"} }`
- **错误**：`503/100004` 任一依赖不可用（`status=degraded`）

---

## 10 用户端错误速查

| 场景 | HTTP | code |
|---|---|---|
| 未登录 / 令牌过期 | 401 | 20001 / 20003 |
| 令牌类型错误（用户访问管理端） | 403 | 20009 |
| 字段校验失败 | 422 | 10001 |
| 手机号已注册 | 409 | 30001 |
| 资料不足无法生成 | 422 | 50004 / 30003 |
| 报告任务进行中 | 409 | 50002 |
| 当日生成配额用尽 | 429 | 50005 / 60005 |
| 签到不可用（免费窗口内 / 不限额度） | 409 | 30015 / 30016 |
| 简历版本冲突 | 409 | 60004 |
| 资源不存在（含他人资源） | 404 | 40001 / 50001 / 60001 / 70001 / 80001 |
| 违规内容拦截 | 422 | 80003 |
| 限流 | 429 | 10004 / 20010 / 80007 |
| AI 侧失败 | 502/503/504 | 100002 / 100003 / 50003 |

## 11 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0-draft | 2026-11-01 | 初稿：8 个分组共 56 个接口 |
| v1.1-draft | 2026-11-08 | 新增 `POST /users/me/quota/check-in`（每日 +3、封顶 20、同日幂等）；补充 `30015` / `30016`，接口总数 57 |

