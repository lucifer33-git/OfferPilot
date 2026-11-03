# 求职小助手 · 接口契约索引（v1.0-draft）

> 产出者：backend-ai · 日期：2026-11-01 · 状态：**待产品经理冻结**
> 面向对象：前端工程师、后端工程师、测试工程师、产品经理。

## 文档结构

| 文档 | 内容 | 何时读 |
|---|---|---|
| [00-conventions.md](./00-conventions.md) | 信封、HTTP 状态码、业务错误码总表、JWT 鉴权与 RBAC、版本控制、限流、校验规则、幂等、异步任务、上传 | **先读，所有接口的共同前提** |
| [01-user-api.md](./01-user-api.md) | 用户端 56 个接口 + 11 个数据模型 | 做 C 端页面、写用户侧后端路由时 |
| [02-admin-api.md](./02-admin-api.md) | 管理端 39 个接口 + 权限矩阵 + 8 个管理模型 | 做运营后台、写管理侧路由时 |
| [10-auth.md](./10-auth.md) | **本轮实施**：登录注册 5 个接口的可开发版本 | 现在就要写代码时，只看这份 |
| 本文件 | 全量接口清单、对接流程、待冻结决策、实现映射 | 排期与联调时 |

## 实施进度

| 范围 | 状态 | 说明 |
|---|---|---|
| 登录注册（`10-auth.md`） | 🟢 **已实现（2026-11-02）** | 5 个接口：验证码、注册、登录、刷新、登出；18 个 pytest 用例通过 |
| JWT 鉴权体系 | 🟢 **已实现（2026-11-03）** | `get_current_user` 依赖、access 与会话绑定（登出即失效）、`GET /users/me`；10 个 pytest 用例通过 |
| 其余用户端 50 个接口 | ⚪ 草案 | 见 `01-user-api.md`，未排期 |
| 管理端 39 个接口 | ⚪ 草案 | 见 `02-admin-api.md`，未排期 |

## 全量接口清单（95 个）

### 用户端（56）

| # | 方法 | 路径 | 说明 |
|---|---|---|---|
| 1 | POST | `/api/v1/auth/verification-codes` | 发送短信验证码 |
| 2 | POST | `/api/v1/auth/register` | 注册 |
| 3 | POST | `/api/v1/auth/login` | 登录（密码/验证码） |
| 4 | POST | `/api/v1/auth/refresh` | 刷新令牌 |
| 5 | POST | `/api/v1/auth/logout` | 退出登录 |
| 6 | POST | `/api/v1/auth/password/reset` | 重置密码 |
| 7 | GET | `/api/v1/users/me` | 获取本人资料 |
| 8 | PATCH | `/api/v1/users/me` | 更新资料 |
| 9 | PUT | `/api/v1/users/me/password` | 修改密码 |
| 10 | DELETE | `/api/v1/users/me` | 注销账号 |
| 11 | GET | `/api/v1/users/me/educations` | 教育经历列表 |
| 12 | POST | `/api/v1/users/me/educations` | 新增教育经历 |
| 13 | PATCH | `/api/v1/users/me/educations/{education_id}` | 更新教育经历 |
| 14 | DELETE | `/api/v1/users/me/educations/{education_id}` | 删除教育经历 |
| 15 | GET | `/api/v1/users/me/projects` | 项目经验列表 |
| 16 | POST | `/api/v1/users/me/projects` | 新增项目经验 |
| 17 | PATCH | `/api/v1/users/me/projects/{project_id}` | 更新项目经验 |
| 18 | DELETE | `/api/v1/users/me/projects/{project_id}` | 删除项目经验 |
| 19 | PUT | `/api/v1/users/me/skills` | 覆盖式更新技能 |
| 20 | GET | `/api/v1/jobs` | 岗位检索 |
| 21 | GET | `/api/v1/jobs/{job_id}` | 岗位详情 |
| 22 | GET | `/api/v1/jobs/{job_id}/gap` | 岗位缺口分析 |
| 23 | GET | `/api/v1/jobs/recommendations` | 个性化推荐 |
| 24 | GET | `/api/v1/dictionaries/industries` | 行业字典 |
| 25 | GET | `/api/v1/dictionaries/skills` | 技能字典 |
| 26 | POST | `/api/v1/reports` | 创建求职报告任务 |
| 27 | GET | `/api/v1/reports` | 我的报告列表 |
| 28 | GET | `/api/v1/reports/{report_id}` | 报告详情/轮询 |
| 29 | DELETE | `/api/v1/reports/{report_id}` | 删除报告 |
| 30 | POST | `/api/v1/resumes` | 智能生成简历 |
| 31 | GET | `/api/v1/resumes` | 简历列表 |
| 32 | GET | `/api/v1/resumes/{resume_id}` | 简历详情 |
| 33 | PATCH | `/api/v1/resumes/{resume_id}` | 编辑简历（乐观锁） |
| 34 | POST | `/api/v1/resumes/{resume_id}/regenerations` | 重新生成 |
| 35 | POST | `/api/v1/resumes/{resume_id}/exports` | 导出 PDF |
| 36 | GET | `/api/v1/resumes/{resume_id}/exports/{export_id}` | 导出任务查询 |
| 37 | DELETE | `/api/v1/resumes/{resume_id}` | 删除简历 |
| 38 | GET | `/api/v1/resume-templates` | 简历模板列表 |
| 39 | POST | `/api/v1/learning/matches` | 生成学习匹配 |
| 40 | GET | `/api/v1/learning/matches` | 匹配列表 |
| 41 | GET | `/api/v1/learning/matches/{match_id}` | 匹配详情 |
| 42 | PATCH | `/api/v1/learning/matches/{match_id}` | 更新学习进度 |
| 43 | GET | `/api/v1/learning/resources/{resource_id}` | 学习资源详情 |
| 44 | GET | `/api/v1/community/posts` | 帖子列表 |
| 45 | POST | `/api/v1/community/posts` | 发帖 |
| 46 | GET | `/api/v1/community/posts/{post_id}` | 帖子详情 |
| 47 | PATCH | `/api/v1/community/posts/{post_id}` | 编辑帖子 |
| 48 | DELETE | `/api/v1/community/posts/{post_id}` | 删除帖子 |
| 49 | POST | `/api/v1/community/posts/{post_id}/likes` | 点赞（幂等） |
| 50 | DELETE | `/api/v1/community/posts/{post_id}/likes` | 取消点赞 |
| 51 | GET | `/api/v1/community/posts/{post_id}/comments` | 评论列表 |
| 52 | POST | `/api/v1/community/posts/{post_id}/comments` | 发表评论 |
| 53 | DELETE | `/api/v1/community/comments/{comment_id}` | 删除评论 |
| 54 | POST | `/api/v1/community/posts/{post_id}/reports` | 举报帖子 |
| 55 | POST | `/api/v1/uploads/presignings` | 申请上传预签名 |
| 56 | GET | `/api/v1/health` | 健康检查 |

### 管理端（39）

| # | 方法 | 路径 | 权限点 |
|---|---|---|---|
| 1 | POST | `/api/v1/admin/auth/login` | — |
| 2 | POST | `/api/v1/admin/auth/refresh` | — |
| 3 | POST | `/api/v1/admin/auth/logout` | — |
| 4 | GET | `/api/v1/admin/auth/me` | — |
| 5 | PUT | `/api/v1/admin/auth/password` | — |
| 6 | POST | `/api/v1/admin/auth/confirmations` | — |
| 7 | GET | `/api/v1/admin/admins` | `admin:manage` |
| 8 | POST | `/api/v1/admin/admins` | `admin:manage` |
| 9 | GET | `/api/v1/admin/admins/{admin_id}` | `admin:manage` |
| 10 | PATCH | `/api/v1/admin/admins/{admin_id}` | `admin:manage` |
| 11 | DELETE | `/api/v1/admin/admins/{admin_id}` | `admin:manage` |
| 12 | POST | `/api/v1/admin/admins/{admin_id}/password-resets` | `admin:manage` |
| 13 | GET | `/api/v1/admin/users` | `user:read` |
| 14 | GET | `/api/v1/admin/users/{user_id}` | `user:read` |
| 15 | PATCH | `/api/v1/admin/users/{user_id}` | `user:write` |
| 16 | DELETE | `/api/v1/admin/users/{user_id}` | `user:write` |
| 17 | POST | `/api/v1/admin/users/{user_id}/password-resets` | `user:write` |
| 18 | GET | `/api/v1/admin/jobs` | `job:read` |
| 19 | POST | `/api/v1/admin/jobs` | `job:write` |
| 20 | GET | `/api/v1/admin/jobs/{job_id}` | `job:read` |
| 21 | PATCH | `/api/v1/admin/jobs/{job_id}` | `job:write` |
| 22 | PATCH | `/api/v1/admin/jobs/{job_id}/status` | `job:write` |
| 23 | DELETE | `/api/v1/admin/jobs/{job_id}` | `job:write` |
| 24 | POST | `/api/v1/admin/jobs/imports` | `job:write` |
| 25 | GET | `/api/v1/admin/jobs/imports/{import_id}` | `job:read` |
| 26 | GET | `/api/v1/admin/moderation/posts` | `content:review` |
| 27 | PATCH | `/api/v1/admin/moderation/posts/{post_id}` | `content:review` |
| 28 | GET | `/api/v1/admin/moderation/reports` | `content:review` |
| 29 | PATCH | `/api/v1/admin/moderation/reports/{report_id}` | `content:review` |
| 30 | POST | `/api/v1/admin/moderation/batch-reviews` | `content:review` |
| 31 | GET | `/api/v1/admin/configs` | `config:read` |
| 32 | GET | `/api/v1/admin/configs/{key}` | `config:read` |
| 33 | PUT | `/api/v1/admin/configs/{key}` | `config:write` |
| 34 | GET | `/api/v1/admin/audit-logs` | `audit:read` |
| 35 | GET | `/api/v1/admin/stats/overview` | `stats:read` |
| 36 | GET | `/api/v1/admin/stats/users` | `stats:read` |
| 37 | GET | `/api/v1/admin/stats/jobs` | `stats:read` |
| 38 | GET | `/api/v1/admin/stats/community` | `stats:read` |
| 39 | GET | `/api/v1/admin/stats/ai` | `stats:read` |

## 前后端对接流程（按依赖顺序）

1. **公共层**：信封解析、错误码映射表、`request_id` 透传、401 自动刷新、429 退避重试。
2. **认证**：验证码 → 注册/登录 → 令牌持久化（access 内存、refresh 安全存储）。
3. **资料**：`GET /users/me` 拉取 → 教育/项目/技能的增删改 → 用 `profile_completeness` 驱动引导页。
4. **岗位**：字典 → 检索 → 详情 → `gap` 缺口分析（核心差异化页面）。
5. **报告**：POST 拿 `task_id` → 按 2 s 起指数退避轮询 → 渲染 `content` 六个区块。
6. **简历**：模板列表 → 生成 → 编辑（带 `version`）→ 导出轮询 → 下载。
7. **学习**：从报告 `skill_gaps` 一键生成匹配 → 进度回写。
8. **社区**：列表/详情/发帖/评论/点赞/举报，注意 `PENDING` 状态文案。
9. **管理端**：登录 → 权限点渲染菜单 → 用户/岗位/审核/配置/看板。

## 联调注意事项

- **不要**在前端硬编码错误文案：用 `code` 映射，`message` 仅作兜底。
- **刷新并发**：多个 401 同时出现时只发一次 refresh，其余请求排队。
- **乐观锁**：简历 `PATCH` 必须带 `version`；收到 `409/60004` 后用 `data.current_version` 重取，禁止静默覆盖。
- **异步任务**：不要用固定间隔死循环轮询；用 `poll_after_seconds` 退避，终态即停。
- **幂等键**：生成类请求的重试要复用同一个 `Idempotency-Key`，否则会产生重复计费任务。
- **时区**：后端返回带偏移时间，前端只做展示格式化，不做时区换算。
- **空值**：字段可能为 `null` 而非缺失，TypeScript 类型要显式 `| null`。

## 与后端实现的映射（`backend/app/`）

| 契约分组 | 规划中的路由模块 |
|---|---|
| 认证 | `app/routers/auth.py` |
| 个人资料 | `app/routers/users.py` |
| 岗位与字典 | `app/routers/jobs.py`、`app/routers/dictionaries.py` |
| 求职报告 | `app/routers/reports.py` |
| 简历与模板 | `app/routers/resumes.py`、`app/routers/resume_templates.py` |
| 学习匹配 | `app/routers/learning.py` |
| 社区 | `app/routers/community.py` |
| 上传与健康检查 | `app/routers/uploads.py`、`app/routers/health.py` |
| 管理端 | `app/routers/admin/*.py`（按上述 8 个分组拆分） |
| 鉴权依赖 | `app/core/security.py`（JWT 解码、`get_current_user`、`require_permission`） |
| 配置 | `app/core/config.py`（pydantic-settings） |

## 待冻结决策（冻结前请逐项确认）

| # | 决策 | 当前契约中的取向 | 影响 |
|---|---|---|---|
| D1 | 注册方式 | 仅手机号 + 短信验证码；邮箱仅作为可选资料字段，不用于登录 | 认证接口、用户表字段 |
| D2 | 岗位数据来源 | `source` ∈ `MANUAL`/`PARTNER`/`CRAWL`，由管理端录入或批量导入 | 是否要做爬虫/合作方同步 |
| D3 | AI 供应商与模型 | `Report.model` 记录实际模型标识；配额按用户/日 | 限流参数、成本核算、`requirements.txt` |
| D4 | 社区是否引入等级/积分 | 本期**不做**，仅发帖/评论/点赞/举报 | 社区域接口数量 |
| D5 | 管理员能否查看完整手机号 | 本期**不开放**，仅脱敏；需要时另加 `user:pii` 权限点 | 隐私合规、审计范围 |
| D6 | 数据保留期限 | 报告 30 天、导出文件 7 天、注销冷静期 30 天、已注销用户关联内容保留 180 天 | 定时清理任务 |

## 变更管理

- 契约变更必须同时：修改对应 `.md` → 更新 `## 变更记录` → 更新本索引的接口计数 → 在 `backend/docs/logs/backend-worklog.md` 追加记录。
- 破坏性变更不得直接改 v1；按 `00-conventions.md` §8 走 `/v2` 并行。
- 契约冻结后，后端 Pydantic 模型与前端 TS 类型**以本目录为唯一事实来源**，代码注释不得另行定义字段。

## 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0-draft | 2026-11-01 | 初稿：通用约定 + 用户端 56 + 管理端 39 = 95 个接口 |
| v0.2-auth | 2026-11-01 | 实施范围收敛为登录注册 5 个接口，新增 `10-auth.md`；`01-user-api.md` §2 与其冲突时以 10 号文档为准 |
