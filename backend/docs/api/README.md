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
| [30-tech-frontier.md](./30-tech-frontier.md) | 技术前沿动态只读接口与 GitHub 采集口径 | 做看板「技术前沿」模块时 |
| [30-agent.md](./30-agent.md) | 智能体知识库、`/help` 等命令入口 | 做智能体命令面板 / 知识库时 |
| [31-community.md](./31-community.md) | 交流社区读写接口与隐式内容审核、留痕 | 做社区页面、审核与申诉时 |
| [32-learning.md](./32-learning.md) | 学习资源库：公开列表/详情/推荐、URL 参考导入、管理员运营与审计 | 做学习规划页、后台资源管理时 |
| [33-ai-config.md](./33-ai-config.md) | BYOK 配置读写/清除/连通性测试；`base_url` 的 SSRF 防护限制与错误码 | 做「模型设置」页、部署与安全评审时 |
| [34-team.md](./34-team.md) | 团队招募申请：公开提交（限流/防刷）+ 管理员读取与状态流转 | 做「加入我们」页、运营后台时 |
| [36-admin-roles.md](./36-admin-roles.md) | 三档角色、配置引导、管理员列表/授予/撤销、最后超管保护与审计 | 做超管后台、角色迁移与权限联调时 |
| [37-feedback.md](./37-feedback.md) | 用户反馈：游客/登录提交、防刷去重、后台学校隔离与状态流转 | 做反馈入口、运营后台反馈页时 |
| [38-assistant.md](./38-assistant.md) | 站内 AI 助手：多轮问答、BYOK 强依赖、上下文预算、限额与错误码 | 做助手对话面板、联调与安全评审时 |
| [39-meta.md](./39-meta.md) | 参考数据：中国城市名单只读接口、个人资料城市校验口径与数据来源 | 做资料表单、城市自动补全时 |
| [40-platform-ai.md](./40-platform-ai.md) | **本轮实施**：平台级 AI 算力（超管配置 key/模型/开关、连通性测试、用量、优先级与全局预算） | 做超管 AI 控制台、部署评审时 |
| [41-changelog.md](./41-changelog.md) | **本轮实施**：公开更新日志接口与 JSON 数据驱动 | 做「更新日志」弹窗/页面时 |
| 本文件 | 全量接口清单、对接流程、待冻结决策、实现映射 | 排期与联调时 |

## 实施进度

| 范围 | 状态 | 说明 |
|---|---|---|
| 登录注册（`10-auth.md`） | 🟢 **已实现（2026-11-02）** | 5 个接口：验证码、注册、登录、刷新、登出；18 个 pytest 用例通过 |
| JWT 鉴权体系 | 🟢 **已实现（2026-11-03）** | `get_current_user` 依赖、access 与会话绑定（登出即失效）、`GET /users/me`；10 个 pytest 用例通过 |
| 简历模板列表 | 🟢 **已实现（2026-11-05）** | `GET /resume-templates` 公开只读，4 个真实可编译 LaTeX 模板 |
| 简历生成（异步） | 🟢 **已实现（2026-11-05，2026-11-08 加排队/免费窗口）** | `POST /resumes` 202 排队 + 轮询 + PDF/.tex 文件流下载；全局并发闸门、同用户单任务、新人 14 天免费，见 `20-resume.md` 第 7 节 |
| 学号直注（公测） | 🟢 **已实现（2026-11-05）** | `REGISTRATION_MODE` 默认 `sms`（fail-closed），见 `10-auth.md` §17 |
| 技术前沿动态（看板） | 🟢 **已实现（2026-11-06）** | GitHub 公开仓库快照 + 只读聚合接口，见 `30-tech-frontier.md`；离线导入与真实刷新脚本分离 |
| 智能体知识库 + 命令入口 | 🟢 **已实现（2026-11-06）** | 24 条结构化知识条目 + `/help`、`/gaps`、`/metric`、`/resources`；未配置 BYOK 也可用，见 `30-agent.md` |
| 社区读写 + 隐式审核 | 🟢 **已实现（2026-11-06）** | 帖子列表/详情、发帖、评论；写入前 `allow/flag/block` 审核并留痕，模型失败降级规则，见 `31-community.md` |
| 学习资源库 + URL 参考导入 | 🟢 **已实现（2026-11-06，2026-11-07 更新）** | 自有 markdown 种子、公开列表/详情/推荐、管理员 CRUD/发布/归档/排序/批量导入与审计、URL 抓取清洗（**SCHOOL_ADMIN / SUPER_ADMIN**）、资料需求反馈（24h 去重 + 限流 + 管理员按岗位聚合）；`users.role` 权限，见 `32-learning.md` |
| 团队招募申请 | 🟢 **已实现（2026-11-06）** | `team_applications` + 公开提交（IP 限流、重复提交、垃圾内容拦截）+ 管理员列表/状态流转；无公开查询，见 `34-team.md` |
| 三校注册 + 分学校名额 | 🟢 **已实现（2026-11-08）** | 邀请码决定学校（SUFE/BUPT/WHUT），学号规则按校配置，默认名额上财 1000、北邮 500、武汉理工 500，合计 2000；`registration-status` 返回分校剩余，见 `10-auth.md` §17–18 |
| 三档角色 + 管理员管理 | 🟢 **已实现（2026-11-08）** | `USER / SCHOOL_ADMIN / SUPER_ADMIN`；仅超管可调管理员接口，最后超管保护 + 审计表；历史 `ADMIN` 迁移为 `SUPER_ADMIN`，见 `36-admin-roles.md` |
| 用户反馈 | 🟢 **已实现（2026-11-08）** | `POST /feedback`（游客/登录均可，复用团队招募垃圾判定）+ `GET /feedback/mine`（仅本人，鉴权 + 分页/状态筛选）+ 后台按学校隔离、状态流转，见 `37-feedback.md` |
| 每日签到领额度 | 🟢 **已实现（2026-11-08）** | `POST /users/me/quota/check-in`：14 天免费窗口结束后每日签到 +3、封顶 20、同 `Asia/Shanghai` 自然日幂等、唯一约束兜底并发；迁移 `0023_quota_check_ins`，见 `01-user-api.md` §3.14 |
| 管理端内容审核（人工） | 🟢 **已实现（2026-11-08）** | 帖子/评论 PENDING 队列、通过/驳回/下架、原始记录与处置留痕；`SCHOOL_ADMIN` 本校、`SUPER_ADMIN` 全部；迁移 `0021_moderation_actions`，见 `02-admin-api.md` §7 |
| 公测底座 | 🟢 **已实现（2026-11-06）** | 单 worker 拒绝、SQLite WAL/busy_timeout、健康检查（DB/存储/版本）、轮转日志、备份脚本、注册开关/名额/邀请码、公开名额状态查询 |
| BYOK 模型配置 + SSRF 防护 | 🟢 **已实现（2026-11-07）** | `GET/PUT/DELETE /ai/config`、`POST /ai/config/test`、`POST /ai/test`；`base_url` 仅 https（http 白名单）、全量 A/AAAA 校验、固定连接 IP、关闭重定向与代理，见 `33-ai-config.md` |
| 站内 AI 助手（多轮问答） | 🟢 **已实现（2026-11-08）** | `POST /assistant/messages` + `GET /assistant/sessions/{id}/messages`；会话/消息持久化、最近 10 轮与 8000 字符预算、知识库上下文、BYOK 强依赖（未配置报 `100006`，不降级模板）、2000 字/每日次数/25 秒超时、规则审核；迁移 `0022_assistant_chat`，见 `38-assistant.md` |
| 参考数据：中国城市名单 | 🟢 **已实现（2026-11-09）** | `GET /meta/cities` 公开只读（724 条，离线内置）；`PATCH /users/me` 的 `city` 按名单校验，非法 `422/10011`，支持「市」后缀与港澳别名归一化，见 `39-meta.md` |
| 平台级 AI 算力 | 🟢 **已实现（2026-11-11）** | 超管 `GET/PUT /admin/ai/platform`、`POST /admin/ai/platform/test`、`GET /admin/ai/platform/usage`；Fernet 加密、只回显后四位、调用优先级（用户 key → 平台 key → `100006`）、全局日预算熔断 `60009`、域名白名单与审计；迁移 `0026_platform_ai`，见 `40-platform-ai.md` |
| 更新日志 | 🟢 **已实现（2026-11-11）** | `GET /changelog` 公开只读，数据来自 `app/data/changelog.json`，按发布日期倒序，见 `41-changelog.md` |
| 修改密码 | 🟢 **已实现（2026-11-11）** | `PUT /users/me/password`：Argon2 校验旧密码、强度与注册一致、新旧不得相同，成功后吊销全部会话；错误码 `30017/30018`，见 `01-user-api.md` §3.3 |
| 其余用户端 49 个接口 | ⚪ 草案 | 见 `01-user-api.md`，未排期 |
| 管理端 40 个接口 | 🟡 部分实现 | 内容审核 6 个已实现（`02-admin-api.md` §7），其余仍为草案 |

## 当前实现契约对照（2026-11-05，以 `backend/app` 代码为准）

> 所有响应统一信封 `{code, message, data, request_id, server_time}`；HTTP 2xx 时 `code=0`。
> 下表只列已实现接口；未列出的接口仍是草案。

| 接口 | 请求 | 响应 | 备注 |
|---|---|---|---|
| `POST /auth/login` | `{phone \| student_id, password}`，二选一且只能一个；无 `login_type` 字段；未知字段 422 | `data.user`（`phone`/`student_id` 已脱敏）+ `data.tokens{access_token, refresh_token, token_type:"Bearer", expires_in}` | 账号或密码错误 401/`20005`；失败过多 429/`20010`；IP 限流 429/`10004` |
| `POST /auth/refresh` | `{refresh_token}` | `data` 直接是令牌对象 `{access_token, refresh_token, token_type, expires_in}`（**不再包 `tokens`**，无 `user`） | access 30 min、refresh 7 天；refresh 轮换；无效 401/`20004` |
| `GET /resume-templates` | 无参数、无鉴权 | `data.templates[]`：`template_id`、`name`、`scenario`、`description`、`preview_url`（本期恒为 `null`）、`recommended`、`columns` | 已挂载；4 个模板：`classic`、`compact`、`academic`、`cjk`；均为真实 LaTeX 版式 |
| `POST /resumes` | Header `Idempotency-Key` **必填** 8–64 位；body `{title?, target_job_id?, template_id?}`（`template_id` 默认 `classic`，取值见上） | **202** `data{task_id, status:"QUEUED", poll_url, quota_remaining, resume_quota_mode, resume_free}` | 未知模板 422/`10001`；同键不同参 409/`10005`；同键同参返回原任务不重复扣额度；同用户已有活动任务且内容不同 409/`50007`；全局排队满 503/`50006`；额度不足 429/`50005`；新人 14 天内不扣额度 |
| `GET /resumes/{task_id}` | Path `task_id`；Bearer | `data.task{task_id, status, title, template, target_job_id, error, created_at, completed_at, artifacts[]}`；`artifacts` 项含 `file_type`(`PDF`/`TEX`)、`mime_type`、`size_bytes`、`sha256`、`download_url` | 状态枚举：`QUEUED`/`PROCESSING`/`SUCCEEDED`/`FAILED`/`TIMEOUT`；失败 `error{code, message, retryable[, line]}`；非本人 404/`10002` |
| `GET /resumes/{task_id}/files/pdf`<br>`GET /resumes/{task_id}/files/tex` | Bearer；无 body | **文件流**（`FileResponse`），`Content-Type: application/pdf` / `application/x-tex`，`Cache-Control: private, no-store` | 不是签名 URL；未成功 409/`10003`；不存在或非本人 404/`10002` |
| `POST /auth/register` | `{method:"sms"\|"student_id", phone?, code?, student_id?, password, nickname?, agree_terms:true}` | **201** `data.user` + `data.tokens`；`Location: /api/v1/users/me` | `method` 默认 `sms`；学号注册时 `phone`/`code` 必须缺省，短信注册时 `student_id` 必须缺省 |
| `POST /auth/verification-codes` | `{phone, scene:"REGISTER"}` | `data{expires_in:300, cooldown_seconds:60, debug_code}` | `debug_code` 仅本地 + `SMS_DEBUG_MODE` 时返回；短信通道关闭时 403/`30006` |
| `GET /auth/registration-status` | 无参数、无鉴权 | `data{registration_open, seat_limit, registered_users, seats_remaining, invite_code_required, default_school_code, schools[]}` | 只读聚合数字，无任何用户信息；`schools[]` 含每校 `seat_limit/registered_users/seats_remaining/invite_code_prefix`；IP 60 次/分钟独立限额，见 `10-auth.md` §18 |
| `GET /users/me` | Bearer | `data.user`（含 `student_id` 脱敏、`role`、`school_code`、`entitlement_type`、`quota_remaining`、`resume_quota_mode`、`resume_free`、`profile_completeness`、`checked_in_today`） | 学号用户 `phone=null`、`student_id` 形如 `20******56`；`role` 为 `USER/SCHOOL_ADMIN/SUPER_ADMIN`；`resume_quota_mode=FREE_WINDOW` 时前端不要显示「已消耗 N 次」；`checked_in_today` 按北京时间自然日查签到记录 |
| `POST /users/me/quota/check-in` | Bearer；无 body、无需 `Idempotency-Key` | `data.check_in{check_in_id, check_in_date, already_checked_in, granted, quota_before, quota_remaining, quota_cap, capped}` | 免费窗口内 409/`30015`；不限额度账号 409/`30016`；同日重复幂等返回原记录，`already_checked_in=true` 且 `granted=0`；已满 20 时首次签到 `granted=0` 且 `capped=true` |
| `GET /admin/admins` | Bearer（仅 `SUPER_ADMIN`）；`school_code`、`page`、`page_size` | `data{items[], page, page_size, total, has_next}` | 管理员列表；非超管 403/`20008`，见 `36-admin-roles.md` |
| `PUT /admin/admins/{student_id}` | Bearer（仅 `SUPER_ADMIN`）；`{role, school_code?}` | `data` 管理端用户摘要 | 授予/变更；最后超管降级 409/`90003`，目标未注册 404/`30002` |
| `DELETE /admin/admins/{student_id}` | Bearer（仅 `SUPER_ADMIN`） | `data` 管理端用户摘要（`role=USER`） | 撤销但保留账号；最后超管 409/`90003` |
| `POST /feedback` | 可选 Bearer；`{type, content, contact?, page_path?}` | `data` 反馈对象 | 游客/登录均可；游客限额更严；垃圾 422/`11001`、重复联系 409/`11002`，见 `37-feedback.md` |
| `GET /admin/feedback` | Bearer（`SCHOOL_ADMIN`/`SUPER_ADMIN`）；`status`、`school_code`、`page`、`page_size` | `data{items[], page, page_size, total, has_next}` | `SCHOOL_ADMIN` 仅本校提交者；`USER` 403/`20008` |
| `PATCH /admin/feedback/{id}` | Bearer（`SCHOOL_ADMIN`/`SUPER_ADMIN`）；`{status}` | `data` 反馈对象 | 状态 `NEW/PROCESSING/RESOLVED/CLOSED`；跨校 404/`10002` |
| `PATCH /users/me` | Bearer；字段：`nickname`、`avatar_object_key`、`real_name`、`gender`、`school`、`school_code`、`major`、`degree`、`graduation_year`、`city`、`target_industries`(≤3)、`target_job_titles`(≤3) | `data.user` | 完整度权重：学校 10 / 专业 10 / 学历 10 / 毕业年份 5 / 城市 10 / 目标行业 5 / 目标岗位 5 / 有教育经历 20 / 有项目 15 / 有技能 10，封顶 100 |
| `PUT /users/me/skills` | `{skills:[{name, level:"BEGINNER"\|"INTERMEDIATE"\|"ADVANCED"}]}`，≤50 | `data.skills[]` | 覆盖式更新；名称重复 422/`10001` |
| `GET /dashboard` | 可选 Bearer；无参数 | `data{metrics{published_jobs, companies, cities, industries, skills, average_salary, total_gap, sample_size}, market_meta{sample_size, collected_at, source, source_note, stat_date, dimensions[], denominator, notes}, breakdowns{city[], job_type[], identity[], education[], major[], skill[]}, recommended_jobs[], recommend_reasons{}}` | `average_salary` 无薪资时 **`null`**（不会返回 0）；`source` 是自由字符串，不是固定枚举；`breakdowns` 每维最多 10 项 |
| `GET /dashboard/market` | 可选 Bearer；`dimension`=`city`/`industry`/`education`/`job_type`/`identity`/`major`/`skill`（默认 `city`）；`limit` 1–50（默认 20） | `data{dimension, total, items[{key, job_count, sample_size, ratio, avg_salary_min, avg_salary_max}], market_meta{...}}` | 未知维度 422/`10001`；`industry` 无数据时返回空 `items`，不报错 |
| `GET /dashboard/tech-frontier` | 可选 Bearer；`page`≥1、`page_size` 1–**50**（默认 6）、`top_n` 1–30（默认 10） | `data{refreshed_at, window_days, new_repos_since, source, source_note, sample_size, top_n, aggregates{languages[], topics[], new_repos_30d}, items[{repo_name, language, stars, description}], page, page_size, total, has_next}` | 条目严格四字段，不返回 URL；无数据时 `refreshed_at=null`、`source=none`；来源/降级提示见 `30-tech-frontier.md` |
| `GET /jobs` | `page`≥1、`page_size` 1–**100**（默认 20）、`q`≤64、`industry_code`/`city` 逗号分隔≤128、`education_required`（`ASSOCIATE`/`BACHELOR`/`MASTER`/`DOCTOR`/`UNLIMITED`）、`salary_min`/`salary_max` 0–1000000、`major`≤64、`skill` 可重复≤10、`gap_only`、`sort`（`-published_at`/`-salary_max`/`gap_count`/`competition_index`） | `data{items[], page, page_size, total, has_next, market_meta}`；`items` 字段：`id`、`title`、`company_id`、`company_name`、`industry_code`、`industry_name`、`city`、`salary_min`、`salary_max`、`education_required`、`majors[]`、`skills[{code, name, required_level}]`、`headcount`、`gap_count`、`competition_index`、`source`、`description`、`requirements`、`status`、`published_at`、`created_at`、`updated_at` | 访客可读；`page_size>100` 直接 422；`salary_min>salary_max` 422/`40002` |
| `POST /agent/commands` | `{command}` 1–500 字符，以 `/` 开头；可选 Bearer | `data{command, intent, answer, entries[], data, requires_auth, authenticated, model_used:false, suggestions[]}`；`/help` 额外返回 `skills[]` | `/help` 未登录/未配置 BYOK 均可用；未知命令 422/`10010`；`/gaps` 未登录 401/`20001`；见 `30-agent.md` |
| `POST /assistant/messages` | Bearer；`{session_id?, message}`（`session_id` 首轮为 `null`，`message` 去空白后 ≤2000） | `data{session_id, user_message, reply, model, context{history_messages, knowledge_chunks, prompt_chars}, usage{input_tokens_est, output_tokens}}`；消息对象 `id/role/content/model/created_at` | 未配置 BYOK 409/`100006`（不降级模板）；超长 422/`100007`；会话越权 404/`100008`；配置不可用 422/`100009`；上游超时 504/`100003`；失败轮次不落库、不扣次数，见 `38-assistant.md` |
| `GET /assistant/sessions/{session_id}/messages` | Bearer；`limit` 1–50（默认 20） | `data{session{id,title,message_count,created_at,updated_at}, messages[]}`，按时间升序 | 仅本人会话；不存在或越权 404/`100008` |
| `GET /community/posts` | `page`≥1、`pageSize` 1–50（默认 5）；无需鉴权 | `data{list[], page, pageSize, total}`；帖子字段 `id/title/author{name,school,avatarText}/tags/createdAt/repliesCount/likes/likedByMe/summary/status` | 仅 `PUBLISHED`；`likedByMe` 表示当前 Bearer 用户是否已点赞（未登录恒为 `false`）；兼容前端 camelCase 契约，见 `31-community.md` |
| `GET /community/posts/{post_id}` | 无需鉴权 | `data` 直接是帖子对象，含 `body` 与 `replies[{id,author,createdAt,content}]` | 不存在或非 `PUBLISHED` → 404/`80001` |
| `POST /community/posts` | Bearer；`{title 2–120, body 2–2000（兼容 content）, tags≤5}` | **201** `data{post, moderation{decision,reason_code,reason,source,model,latency_ms,error_kind,audit_content_id}}` | `allow`→PUBLISHED；`flag`→PENDING；`block`→422/`80003` 且不落库；模型失败降级规则 |
| `POST /community/posts/{post_id}/comments` | Bearer；`{body 2–1000（兼容 content）}` | **201** `data{comment, moderation}` | 帖子不存在 404/`80001`；非 PUBLISHED 403/`80006`；只有 PUBLISHED 评论计入 `repliesCount` |
| `GET /learning/resources` | `category`（`COMPUTER`/`FINANCE_ACCOUNTING`/`ENGLISH_GRAMMAR`/`MATH_CALCULUS`/`MATH_LINEAR_ALGEBRA`/`MATH_PROB_STATS`）、`tag`（可重复）、`audience`、`difficulty`、`q`≤64、`page`≥1、`page_size` 1–50 | `data{items[], page, page_size, total, has_next}` | 只返回 `PUBLISHED`；列表不含正文；非法分类/难度 422/`70012`；见 `32-learning.md` |
| `GET /learning/resources/{resource_id}` | `resource_id` 即 `slug` | `data` 为资源对象，含 `body_markdown` | 草稿/归档/不存在统一 404/`70011` |
| `GET /learning/recommendations` | Bearer；`plan_id?`、`limit` 1–30 | `data{plan, reason, items[], matched_skills[]}`；`items[].resource/matched_skills/score` | 无计划 200 + `NO_ACTIVE_PLAN`；指定他人计划 404/`10002` |
| `POST /learning/references` | Bearer + **SCHOOL_ADMIN / SUPER_ADMIN**；`{url}` | **201** 资源对象（`DRAFT`/`URL_IMPORT`）+ `preview_markdown` | 2026-11-07 收紧为管理员专属（非管理员 403/`20008`）；仅返回清洗后 markdown；错误码 `70014–70019` |
| `POST /learning/resource-requests` | Bearer；`{target_job_title, note?}`（兼容 `targetJobTitle` / `description`） | **201** 新建 / **200** 24h 内重复（`created:false`） | 同一用户同岗位 24h 去重；5 次/小时，超出 429/`10004`；见 `32-learning.md` §9 |
| `GET /learning/admin/resource-requests` | Bearer + SCHOOL_ADMIN / SUPER_ADMIN；`status?`、`page`、`page_size` | `data{items[{target_job_title, role_key, role_name, count, pending_count, latest_at}], page, page_size, total, has_next}` | 按岗位词聚合，用于排补充优先级 |
| `GET/POST/PATCH /learning/admin/resources`<br>`GET /learning/admin/resources/{id}`<br>`POST /learning/admin/resources/import`<br>`GET /learning/admin/resources/{id}/audits` | Bearer + `users.role` 为 `SCHOOL_ADMIN` / `SUPER_ADMIN`；批量导入 multipart md | 标准分页 / 资源对象（详情含正文）/ 导入汇总 / 审计分页 | 非管理员 403/`20008`；`slug` 重复 409/`70013`；每次变更写审计 |
| `GET/PUT/DELETE /ai/config`<br>`POST /ai/config/test`<br>`POST /ai/test` | Bearer；`{provider, baseUrl?, model?, apiKey?}`（兼容 snake_case）；`PUT` 先探测后落库 | `data{available, configured, provider, baseUrl, model, apiKeyTail, status, usage, updatedAt}`；测试接口返回 `ok/latencyMs/models` | 只回显密钥后四位；`base_url` 仅 https（`AI_HTTP_ALLOWED_HOSTS` 可放行指定 http 域名）；私网/回环/链路本地/元数据地址与重定向统一 422/`60008`；见 `33-ai-config.md` |
| `GET/PUT /admin/ai/platform`<br>`POST /admin/ai/platform/test`<br>`GET /admin/ai/platform/usage` | Bearer（仅 `SUPER_ADMIN`）；`PUT` 字段 `provider/base_url/model_name/api_key/status` 全部可选，传了才覆盖 | `data{available, configured, provider, base_url, model_name, key_hint, has_key, status, updated_at, updated_by_student_id}`；测试返回 `ok/latency_ms/upstream_status/error_kind`；用量返回 `global/today/limits/top_users` | 密钥只回显后四位；`base_url` 需命中预设或 `PLATFORM_AI_ALLOWED_HOSTS`，否则 422/`60008`；平台 `DISABLED` 视同未配置；全局预算超限 429/`60009`；见 `40-platform-ai.md` |
| `PUT /users/me/password` | Bearer；`{old_password, new_password}`（8–64） | `data{changed, revoked_sessions}` | 旧密码错误 422/`30017`；新旧相同 422/`30018`；强度不足 422/`30004`；成功后全部会话失效 |
| `GET /changelog` | 无参数、无鉴权 | `data{latest_version, items[{version, title, released_at, entries[{type, text}]}]}` | 公开只读；按 `released_at` 倒序；数据来自 `app/data/changelog.json`；见 `41-changelog.md` |

> 教育 / 项目接口已全部实现（`GET/POST/PATCH/DELETE /users/me/educations`、`GET/POST/PATCH/DELETE /users/me/projects`，见下方接口清单），但**前端暂无这三类数据的录入入口**。简历正文依赖它们，演示/联调前用 `python scripts/seed_demo_resume.py --student-id <学号>` 通过真实接口幂等播种（详见 `docs/demo/演示前准备清单.md`）。

### `market_meta` 实际值说明（第 6 条）

- 代码口径：聚合表 `job_market_stats` 有数据时，`sample_size=Σ city 维度 job_count`（等于样本总量）、`collected_at=max(collected_at)`、`source=`该批行的 `source` 去重后逗号拼接；为空串时 `source="dataset"`；聚合表无数据时回退 `jobs` 表（`source="jobs"`、`sample_size`=已发布岗位数、`collected_at`=`null`）。
- 仓库内数据集（`backend/data/jobs/normalized/jobs_samples.csv`，`is_active=1` 共 1245 条）：`sample_size=1245`、`collected_at=2026-11-04T17:23:35+08:00`、`stat_date=2026-11-04`、来源 id 为 **`jd_campus` / `tencent_campus`**（英文 id；中文名仅存在于数据集元数据）。
- **导入方式**：在 `backend` 目录执行 `python scripts/import_market_stats.py`。脚本只读 `normalized/jobs_samples.csv`，按 `stat_date` 先删后插（幂等），写入应用库 `job_market_stats`。实测返回：`{"stat_date":"2026-11-04","deleted":88,"inserted":88,"sample_size":1245,"source":"jd_campus,tencent_campus","dimensions":{"CITY":27,"JOB_TYPE":9,"IDENTITY":3,"EDUCATION":6,"MAJOR":13,"SKILL":30}}`。
- **未导入时的回退口径**：`GET /dashboard` 与 `GET /jobs` 的 `market_meta` 都会回退为 `source="jobs"`、`sample_size`=已发布岗位数、`collected_at=null`、`stat_date=null`。**不要以为「看板显示 1245 条」永远成立**，它以 `job_market_stats` 存在当日数据为前提。
- **岗位列表**：`GET /jobs` 的列表项读 `jobs` 表，需执行 `python scripts/import_jobs_samples.py` 导入 `data/jobs/normalized/jobs_samples.csv`（幂等，实测 `total=1245`）。CSV 无薪资列，`salary_min` / `salary_max` 返回 `null`；无描述/要求原文，`description` / `requirements` 为空串；腾讯 888 条 `published_at` 回退为 `collected_at`。

### 多维岗位统计字段与口径（v0.3.3）

`GET /dashboard` 新增 `data.breakdowns`；`market_meta` 新增 `dimensions` / `denominator` / `notes`。

| 字段 | 类型 | 说明 |
|---|---|---|
| `breakdowns.city` | array | 城市分布，最多 10 项 |
| `breakdowns.job_type` | array | 岗位类型（`job_family`）分布 |
| `breakdowns.identity` | array | 实习 / 应届 / 社招，固定 3 项（`社招` 可为 0） |
| `breakdowns.education` | array | 学历要求原始值分布（含 `未提及`） |
| `breakdowns.major` | array | 专业要求分布（一岗多值） |
| `breakdowns.skill` | array | 技能要求 Top N（一岗多值，落库 Top 30） |
| `breakdowns.*[].key` | string | 维度取值 |
| `breakdowns.*[].job_count` | int | 命中岗位数（技能/专业为“含该值的岗位数”） |
| `breakdowns.*[].sample_size` | int | 该分组样本量，等于 `job_count` |
| `breakdowns.*[].ratio` | float \| null | `job_count / denominator`，保留 4 位小数 |
| `breakdowns.*[].avg_salary_min` / `avg_salary_max` | int \| null | 数据集无薪资时为 `null` |
| `market_meta.dimensions` | string[] | 当前快照可用维度（小写：`city`/`job_type`/`identity`/`education`/`major`/`skill`） |
| `market_meta.denominator` | int | 占比分母 = 城市维度 `job_count` 之和 = 样本总量（1245） |
| `market_meta.notes` | string | 口径文字说明，前端可直接展示 |

`GET /dashboard/market` 支持上述全部维度，另保留 `industry`（数据集无行业字段，返回空 `items`）。

统计口径：

- **数据源**：`normalized/jobs_samples.csv` 中 `is_active=1` 的在招样本；导入顺序为 `import_jobs_samples.py` → `import_market_stats.py`，数据集更新后按同一顺序重跑。
- **城市**：取 `primary_city`（每个岗位只计 1 个主城市），各行之和等于样本总量。
- **岗位类型**：取 `job_family`。
- **身份**：按 `audience` / `recruitment_type` 判定 `实习` / `应届` / `社招`；本数据集只有校招，`社招` 真实计数为 0，仍显式写入 0。
- **学历**：取 `education_required` 原始值；缺失写 `未提及`，不推断。
- **专业 / 技能**：一岗多值（`|` 分隔），缺失写 `不限`；因此占比之和可能超过 100%。
- **技能 Top N**：落库按命中岗位数保留 Top 30；接口默认返回 20 项，`limit` 最大 50。
- **薪资**：CSV 无薪资字段 → `avg_salary_*` / `median_salary` 均为 `NULL`，`average_salary` 返回 `null`，**不估算、不填 0**。
- **companies**：`companies` 表真实行数（实测 2：腾讯、京东），不是估算值。
- **industries**：CSV 无行业字段、`jobs.industry_code` 为空 → `industries=0`。**这是数据缺失，不是 bug**；拿到带行业字段的数据源后重跑导入即可恢复。
- **幂等**：`import_market_stats.py` 按 `stat_date` 先删后插；实测重复执行 `deleted=88, inserted=88, rows_after_commit=88`，其他日期快照不受影响。

### 公测学号直注（第 3 条补充）

| 项 | 值 |
|---|---|
| 开关 | `REGISTRATION_MODE=sms`（默认，仅短信）/ `student_id`（仅学号）/ `both` |
| 生产保护 | `APP_ENV=production` 时还需 `STUDENT_ID_PUBLIC_BETA=true`；任一条件不满足，学号通道返回 403/`30006` |
| 学号规则 | `STUDENT_ID_PATTERN`（默认 `^20(?:1[8-9]\|2[0-9]\|3[0-5])[0-9]{6}$`：4 位年份 2018–2035 + 6 位编号，共 10 位 ASCII 数字，例 `2025111191`）；可选 `STUDENT_ID_WHITELIST_FILE` |
| 注册字段 | `method="student_id"`、`student_id`、`password`（8–64，沿用密码策略）、`nickname?`、`agree_terms=true` |
| 登录字段 | `student_id` + `password`（与 `phone` 二选一） |
| 错误码 | `30006` 通道未开放(403)、`30007` 学号格式不正确(422)、`30008` 注册失败/已注册/白名单未命中(409，同一文案)、`30009` 白名单不可用(503)、`10004` 限流(429) |
| 脱敏 | 学号保留前后各 2 位（如 `20******56`）；日志与错误响应不出现完整学号 |
| 关闭方式 | 改 `REGISTRATION_MODE=sms` 并重启；**不需要数据迁移**（`users.student_id` 保留为可空唯一列，已有数据不受影响） |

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
| 49 | PUT | `/api/v1/community/posts/{post_id}/like` | 点赞（幂等） |
| 50 | DELETE | `/api/v1/community/posts/{post_id}/like` | 取消点赞 |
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
| 26 | GET | `/api/v1/admin/moderation/posts` | `SCHOOL_ADMIN` / `SUPER_ADMIN` |
| 27 | GET | `/api/v1/admin/moderation/comments` | `SCHOOL_ADMIN` / `SUPER_ADMIN` |
| 28 | PATCH | `/api/v1/admin/moderation/posts/{post_id}` | `SCHOOL_ADMIN` / `SUPER_ADMIN` |
| 29 | PATCH | `/api/v1/admin/moderation/comments/{comment_id}` | `SCHOOL_ADMIN` / `SUPER_ADMIN` |
| 30 | GET | `/api/v1/admin/moderation/records` | `SCHOOL_ADMIN` / `SUPER_ADMIN` |
| 31 | GET | `/api/v1/admin/moderation/actions` | `SCHOOL_ADMIN` / `SUPER_ADMIN` |
| 32 | GET | `/api/v1/admin/configs` | `config:read` |
| 33 | GET | `/api/v1/admin/configs/{key}` | `config:read` |
| 34 | PUT | `/api/v1/admin/configs/{key}` | `config:write` |
| 35 | GET | `/api/v1/admin/audit-logs` | `audit:read` |
| 36 | GET | `/api/v1/admin/stats/overview` | `stats:read` |
| 37 | GET | `/api/v1/admin/stats/users` | `stats:read` |
| 38 | GET | `/api/v1/admin/stats/jobs` | `stats:read` |
| 39 | GET | `/api/v1/admin/stats/community` | `stats:read` |
| 40 | GET | `/api/v1/admin/stats/ai` | `stats:read` |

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
| v0.3-beta | 2026-11-05 | 简历生成改异步（`20-resume.md`）、新增 `GET /resume-templates`、新增公测学号直注通道（`10-auth.md` §17）；接口清单实际落地 59 个 |
| v0.3.1 | 2026-11-05 | 新增 `scripts/import_market_stats.py`，看板 `market_meta` 可返回真实数据集口径；补充未导入时的回退说明；修正 0010 迁移在 SQLite 下的兼容性 |
| v0.3.2 | 2026-11-05 | 新增 `scripts/import_jobs_samples.py`，`jobs` 表可导入 1245 条样本；薪资改为可空（`0011`）；简历任务启动兜底 `RESUME_TASK_INTERRUPTED` |
| v0.3.3 | 2026-11-06 | 岗位市场统计扩展为多维（城市/岗位类型/身份/学历/专业/技能，`0013`）；`/dashboard` 新增 `breakdowns` 与 `market_meta.dimensions/denominator/notes`；`/dashboard/market` 支持新维度；导入脚本改读 `jobs_samples.csv` |
| v0.3.4 | 2026-11-06 | 学号规则收紧为 4 位年份（2018–2035）+ 6 位编号共 10 位；确认 `student_id` 数据库唯一索引；并发重复注册失败方返回 `409/30008` |
| v0.3.5 | 2026-11-06 | 新增 `30-tech-frontier.md`：GitHub 公开仓库快照（`tech_frontier_repos`）+ `GET /dashboard/tech-frontier` 只读聚合接口；离线固定快照导入与真实刷新脚本分离，补限流/缓存/降级说明 |
| v0.3.6 | 2026-11-06 | 新增 `30-agent.md`（知识库 + 命令入口，`/help` 无 BYOK 可用）与 `31-community.md`（社区读写 + 隐式审核 `allow/flag/block` 与留痕）；迁移 `0015` 新增 4 张表；通用错误码补 `10010` |
| v0.3.7 | 2026-11-06 | 新增 `32-learning.md`：学习资源库（`learning_resources` + 审计）、公开列表/详情/推荐、管理员 CRUD/发布/归档/排序/批量导入、URL 参考抓取清洗；迁移 `0016` 新增 `users.role` 与 2 张表；错误码补 `70011–70019` |
| v0.3.8 | 2026-11-06 | 公测收口：单 worker 硬约束、健康检查扩存储、轮转日志、`scripts/backup_db.py`、注册开关/名额/邀请码（`30010–30012`）、社区待审帖作者可见、求职报告 PDF 导出；新增 `34-team.md` 与迁移 `0017_team_applications`（`11001/11002/11004`） |
| v0.3.9 | 2026-11-07 | 模板标识统一：报告与学习规划顶层统一返回 `generated_by`（`model`/`template`）与 `is_placeholder`，保留 `generator` 追溯；`/learning/references` 收紧为 `SCHOOL_ADMIN / SUPER_ADMIN`；新增 `POST /learning/resource-requests`（24h 去重 + 限流）与 `GET /learning/admin/resource-requests`（按岗位聚合）；学习规划/岗位映射迁移 `0018`、资料需求迁移 `0019` |
| v0.3.10 | 2026-11-07 | 新增 `33-ai-config.md`；`/ai/config` 修复 SSRF：`base_url` 仅 https（http 白名单）、全量 A/AAAA 校验、拒绝回环/私网/链路本地/保留/元数据地址、固定已校验 IP 防 DNS rebinding、关闭重定向与环境代理，统一 422/`60008`；新增 `AI_HTTP_ALLOWED_HOSTS` |
| v0.3.11 | 2026-11-08 | 角色升级为 `USER/SCHOOL_ADMIN/SUPER_ADMIN`（历史 `ADMIN`→`SUPER_ADMIN`）；三校注册（邀请码定校、分学校名额默认 1000/500/500、总 2000）；新增 `36-admin-roles.md`（管理员管理 + 审计 + 最后超管保护）与 `37-feedback.md`（反馈提交 + 后台学校隔离）；`/users/me`、登录/注册响应补 `school_code`；错误码补 `30013/30014`；迁移 `0020_school_roles_feedback` |
| v0.3.12 | 2026-11-08 | 新增 `GET /feedback/mine`（登录用户仅看本人反馈，分页/状态筛选）；文档明确 `PUT/DELETE /admin/admins/{student_id}` 返回裸管理员对象、`GET /admin/feedback` 只返回 `school_code` 不返回 `school_name` |
| v0.3.13 | 2026-11-08 | 管理端内容审核落地：`GET/PATCH /admin/moderation/posts|comments` 待审队列与通过/驳回/下架，`GET /admin/moderation/records|actions` 原始记录与处置留痕；作者端可回显本人 `PENDING/REMOVED` 内容与 `review`；错误码补 `80008`；迁移 `0021_moderation_actions`；`02-admin-api.md` 第 7 章转为实现契约 |
| v0.3.14 | 2026-11-08 | 新增 `38-assistant.md`：站内 AI 助手 `POST /assistant/messages` + `GET /assistant/sessions/{id}/messages`；多轮持久化（最近 10 轮 / 8000 字符预算）、BYOK 强依赖（未配置 409/`100006`，不降级模板）、知识库上下文（2000 字符预算）、2000 字上限（`100007`）、每日次数/token 限额（`60005`）、25 秒硬超时（`100003`）、规则审核（`80003`）；错误码补 `100006–100009`；迁移 `0022_assistant_chat` |
| v0.3.15 | 2026-11-11 | 新增 `40-platform-ai.md`：平台级 AI 算力（超管配置/测试/用量、调用优先级、全局日预算 `60009`、域名白名单、审计）；迁移 `0026_platform_ai`。新增 `41-changelog.md`：公开 `GET /changelog`。`PUT /users/me/password` 实现并吊销全部会话（`30017/30018`） |
