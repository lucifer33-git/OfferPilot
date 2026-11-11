# 后端工作日志

> 依据 AGENT.md「每次产出必须有日志记录，每条日志应表明产出内容、时间戳、产出者」。
> 时区统一 Asia/Shanghai（UTC+8）。追加式记录，禁止修改历史条目。
> 产出者命名：`backend-ai`（本工作区后端开发身份）。

---

## 2026-11-01 16:55 +08:00 — 上下文对齐

- **产出者**：backend-ai
- **产出内容**：无文件产出。通读 `AGENT.md` 与 `AGENT_PROMPT/` 全部 4 份角色 prompt，只读巡检 `backend/` 现状（`main.py` 7 行 hello world；无 `requirements.txt`；`.venv` 为 Python 3.13.9 + fastapi 0.162.0 手工装包；无 SQLAlchemy/Alembic/LangChain/pytest/ruff；目录非 git 仓库）。
- **发现的歧义**：`AGENT_PROMPT/` 缺 backend 开发角色 prompt，且既有 4 个角色均声明“不改后端业务代码”。
- **校验方式**：文件读取与 `pip list` 输出比对。

## 2026-11-01 16:55 +08:00 — 人类决策确认（审计记录）

| 决策 | 结论 | 确认方式 |
|---|---|---|
| D1 角色 | 本次会话口头授权 backend-ai 作为后端开发身份，不受 AGENT_PROMPT 缺位影响 | 人类在会话中明确选择 |
| D2 本会话边界 | 允许写非代码文件；**不生成任何 `.py` 业务代码** | 人类在会话中明确选择 |
| D3 数据库 | MVP 以 SQLite（`aiosqlite`）先行，MySQL 8.0 后续经 Alembic 迁移 | 人类在会话中明确选择 |

## 2026-11-01 16:55 +08:00 — 依赖清单落地

- **产出者**：backend-ai
- **产出内容**：新建 [`backend/requirements.txt`](../requirements.txt)。按 FastAPI 官方工程习惯分区登记：Web 运行时、Pydantic/配置、持久化（SQLAlchemy 2.x 异步 + aiosqlite + Alembic）、LangChain、pytest 测试栈、ruff。版本经 `pip index versions` 于 2026-11-01 校验：sqlalchemy 2.1.6 / alembic 1.20.1 / aiosqlite 0.22.1 / langchain 1.4.7 / langchain-core 1.7.3 / pytest 9.2.0 / pytest-asyncio 1.4.1 / pytest-cov 7.1.0 / ruff 0.17.3。
- **未落地项**：模型供应商 SDK 未登记（供应商未冻结）；`asyncmy` 以注释形式预留给阶段二 MySQL。
- **校验方式**：`pip index versions` 逐一确认版本存在；文件按分区注释书写，可直接 `pip install -r`。

## 2026-11-01 17:10 +08:00 — FastAPI 工程骨架

- **产出者**：backend-ai
- **产出内容**：新建 `app/` 包，共 6 个文件：
  - `app/__init__.py`
  - `app/main.py`（`FastAPI(title="Agent-Job-Search API", version="0.1.0")`，预留「路由注册区」注释块）
  - `app/routers/__init__.py`、`app/schemas/__init__.py`、`app/core/__init__.py`、`app/utils/__init__.py`
- **边界**：未添加任何端点、中间件、数据库或业务逻辑；`backend/main.py` 未改动。
- **校验方式**：
  1. 导入检查 `.venv\Scripts\python.exe -c "from app.main import app"` → `title=Agent-Job-Search API`、`version=0.1.0`、`routes=4`（均为 FastAPI 内置文档路由）。
  2. 冒烟测试 `uvicorn app.main:app --port 8123` → `/openapi.json` 返回 HTTP 200（openapi 3.1.0，`paths` 为空，符合“无业务接口”）；`/docs` 返回 HTTP 200（1019 bytes）。
  3. 测试后进程已回收，`Get-NetTCPConnection -LocalPort 8123` 确认无残留监听。
- **遗留**：仓库根 `backend/main.py`（旧 hello world 入口）与新入口并存，形成双入口歧义，待人类确认删除或迁移。

## 2026-11-01 17:12 +08:00 — 删除旧入口（人类指令：删除）

- **产出者**：backend-ai
- **指令来源**：人类对本会话「双入口待决问题」回复“删除”。
- **删除前核对**：`Get-Item -LiteralPath D:\Agent-Job-Search\backend\main.py` → 120 bytes，LastWriteTime 2026-11-01 16:25。
- **动作**：
  1. 删除 `backend/main.py`。
  2. 顺带清除 `backend/__pycache__/`（其中仅剩 `main.cpython-313.pyc` 陈旧字节码，已无对应源文件）。
- **校验**：删除后 `Test-Path` 两者均为 `False`；`backend/` 顶层只剩 `.venv/`、`app/`、`docs/`、`requirements.txt`；重启冒烟 `uvicorn app.main:app --port 8124` → `/openapi.json` **HTTP 200**，`paths=[]`（仍无业务接口）。
- **结论**：入口唯一，启动命令统一为 `uvicorn app.main:app --reload`（在 backend 目录下）。

## 2026-11-01 17:36 +08:00 — 接口契约文档（用户端 + 管理端）

- **产出者**：backend-ai
- **产出内容**：新建 `backend/docs/api/` 四份文档：
  1. `00-conventions.md`（19.7 KB）：统一信封、2xx/4xx/5xx 使用场景、10 组共 61 条业务错误码、JWT 鉴权与 RBAC、版本控制、限流配额表、校验规则、幂等、异步任务、纯 JSON 上传、日志追踪。
  2. `01-user-api.md`（36.2 KB）：11 个数据模型 + 用户端 56 个接口（认证 6、资料 13、岗位缺口 6、报告 4、简历 9、学习 5、社区 11、通用 2）。
  3. `02-admin-api.md`（25.8 KB）：RBAC 权限矩阵（3 角色 × 10 权限点）+ 8 个管理模型 + 管理端 39 个接口（认证 6、管理员 6、用户 5、岗位 8、审核 5、配置 3、审计 1、看板 5）。
  4. `README.md`（11.2 KB）：全量 95 接口清单、对接流程、联调注意事项、`app/routers` 实现映射、待冻结决策 D1–D6。
- **关键设计**：`code` 与 HTTP 状态码强一致（禁止 HTTP 200 + 业务失败）；用户令牌 30 min + 刷新令牌一次性轮换；管理端独立 `aud=admin`，权限点服务端按角色实时映射；生成类接口统一 202 + 幂等键；破坏性管理操作需 `X-Confirm-Token`；删除统一 204。
- **校验方式**（脚本化比对，非目测）：
  - 正则提取两份契约中的 `METHOD /api/v1...` → 用户端 56 条、管理端 39 条，各自无重复，两文档间无路径重叠。
  - README 索引行 95 条，与细节文档逐条双向比对，无缺失、无多余。
- **约束遵守**：未生成任何 `.py` 代码；未修改 `app/` 下已存在文件；契约状态标记为 `v1.0-draft（待产品经理冻结）`，符合 AGENT.md「未通过人工审计不擅自实施方案」。
- **待确认**：README 中 D1–D6（注册方式、岗位数据来源、AI 供应商、社区是否做等级、管理员是否可查完整手机号、数据保留期限）。

## 2026-11-01 17:43 +08:00 — 登录注册契约收敛（人类指令：本轮只做登录注册）

- **产出者**：backend-ai
- **指令来源**：人类「本轮对话只需要登陆注册的接口，先做登录注册的接口契约，其他暂时不管」。
- **产出内容**：
  1. 新增 `backend/docs/api/10-auth.md`（17.5 KB）：5 个接口的完整可开发契约——发送验证码、注册、登录、刷新令牌、退出登录；含请求头、请求体字段（类型/必填/约束）、成功响应示例、业务规则、错误码矩阵、限流、安全要求、前端对接流程、20 条验收用例。
  2. 修改 `01-user-api.md` §2：加「本轮实施范围已收敛，冲突以 10-auth.md 为准」提示。
  3. 修改 `README.md`：新增 `10-auth.md` 索引行、`实施进度` 表（登录注册 🟢 实施中 / 其余 51 + 管理端 39 ⚪ 草案）、变更记录 `v0.2-auth`。
- **相对 01 草案的 5 处收敛**：登录改为 `phone+password`（去掉 `login_type`/`account`/验证码登录）；验证码场景仅 `REGISTER`；刷新令牌新增 **5 秒幂等窗口**（并发刷新不误判复用）；新增 `typ` 声明区分 access/refresh；登出允许不带 Bearer（access 过期也能登出）。
- **校验方式**（脚本，非目测）：
  - 提取 `METHOD /api/v1` → 5 条，与 §2 总览表一致。
  - 错误表提取 11 个业务码 → 全部在 `00-conventions.md` 有定义，无未定义码。
  - README 中 `10-auth.md` 链接与实施进度行均已写入。
- **约束遵守**：未生成任何 `.py` 代码；未改动 `app/`；契约标记 `v0.2（auth only）`，待产品经理冻结。
- **待确认**：Q1 邮箱注册/找回密码、Q2 协议版本记录、Q3 注销 30 天自动恢复、Q4 短信服务商选型。

## 2026-11-01 20:54 +08:00 — 初始化 Git 仓库并推送 Gitee（人类指令）

- **产出者**：backend-ai
- **指令来源**：人类要求将工作区整体推送到 `gitee.com/lucy33_admin/offer-pilot` 的 `Ver.Wang` 分支。
- **凭据处理（安全约束）**：令牌仅在单条命令的进程内通过 `http.extraHeader` 传递，**未写入任何文件、未写入 `.git/config`、未配置 credential helper、命令输出已脱敏**；推送后核验 `.git/` 内无 `Authorization`/令牌残留。仓库 remote 为不含凭据的裸地址。
- **执行步骤**：
  1. 新建 `.gitignore`（排除 `.venv/`、`__pycache__/`、`.env*`、`*.db`、`*.log` 等）与 `.gitattributes`（统一 LF）。
  2. `git init -b Ver.Wang`，提交 `1f8b1ba`「chore: 初始化项目骨架与接口契约」，共 20 个文件；`.venv` 与字节码未入库。
  3. 探测远端：`Ver.Wang` 已存在（`0cedf8b first commit`，仅含 `README.md`），故**未强推**，改用 `git rebase origin/Ver.Wang` 叠加，保持线性历史。
  4. `git push -u origin Ver.Wang`：`0cedf8b..1f8b1ba` 快进推送成功。
- **校验**：
  - 远端 `origin/Ver.Wang` HEAD = `1f8b1ba9962f2acc95e9157ac9fc8778953acee3`，与本地一致。
  - 远端树 21 个文件（含原有 `README.md`），本地/远端一致；`.venv`/`__pycache__` 命中数 **0**。
  - `.git/config` 仅含裸 remote URL 与分支跟踪信息；仓库级 `credential.helper` 未写入。
- **提交身份**：`Agent Job Search Bot <bot@agent-job-search.local>`，未冒用 Gitee 账号，避免错误归属。
- **提醒**：令牌已在对话中出现，建议立即在 Gitee 后台轮换，并核对该令牌权限范围。

## 2026-11-02 20:05 +08:00 — 登录注册接口实现

- **产出者**：backend-ai
- **指令来源**：人类「确认后端 FastAPI 工程已经搭建完毕，然后开始开发后端登录 api 接口」。
- **工程确认**：`app/` 6 个模块可导入、4 条内置路由、工作区干净；缺 SQLAlchemy/Alembic/JWT/Argon2/pytest，先补依赖。
- **依赖变更**：`requirements.txt` 新增 `pyjwt==2.15.1`、`argon2-cffi==25.1.0`（版本经 `pip index versions` 核对）；`pip install -r` 成功，`greenlet 3.5.6` 有 py3.13 wheel，未降级解释器。
- **新增代码（17 个文件）**：
  - `app/core/{config,errors,security,rate_limit}.py`
  - `app/db/{__init__,base,session}.py`
  - `app/models/{__init__,user,user_session,verification_code}.py`
  - `app/schemas/auth.py`、`app/services/{__init__,auth,verification}.py`
  - `app/routers/auth.py`、`app/utils/{context,masking}.py`
  - `tests/{conftest,test_auth}.py`、`pyproject.toml`、`.env.example`
- **修改**：`app/main.py`（中间件、异常处理、路由挂载、lifespan 建表）。
- **关键实现**：
  1. 统一信封与错误码：HTTP 2xx ⟺ `code=0`；校验失败返回 `data.errors[]`（字段路径 + 机器码 + 中文文案）。
  2. Argon2id（m=64MB, t=3, p=4）；账号不存在也执行一次 dummy 校验，抹平时序差异。
  3. 刷新令牌轮换：`user_sessions` 记录 jti/issued_at/rotated_at/replaced_by；同 `issued_at` + 同 jti 的 HS256 签发是确定性的，**5 秒宽限期内重放返回同一组令牌**，超窗复用撤销全部会话。
  4. 验证码：只存 SHA-256，60 秒冷却、5 条/日、错 5 次作废、单次使用；local 环境经 `debug_code` 回显。
  5. 限流与锁定：进程内滑动窗口（IP 维度）+ 手机号连续失败 10 次锁 15 分钟。
- **修复缺陷**：`naive datetime.timestamp()` 会按本地时区（+08:00）解释，导致 access 令牌 `iat` 偏移 8 小时、签发即过期（refresh 寿命 7 天所以未暴露）。改为 `_to_epoch()` 显式按 UTC 换算，用例「access 当 refresh 用 → 401/20002」暴露并覆盖该问题。
- **验证**：
  1. `pytest -q` → **18 passed**（注册/重复、验证码错误与复用、弱密码、协议未勾选、未知字段、登录成功/失败文案一致/禁用/锁定、刷新轮换/宽限期/超窗复用、类型混用、登出幂等、logout_all、信封与 request_id）。
  2. `ruff check app tests` → **All checks passed**（配置 `pyproject.toml`，routers 允许 B008）。
  3. 真实 uvicorn 冒烟（独立临时库，10 项）：验证码 200；注册 201 且手机号脱敏；登录 200；刷新轮换 True；宽限期重放同组 True；登出 revoked=1；登出后刷新 401/20004；错误密码 401/20005；access 当 refresh 401/20002；缺字段 422/10001。
- **已知偏差**：见 `docs/api/10-auth.md` §16（access 黑名单未做、限流为进程内、无真实短信网关、未接 Alembic、users 表仅认证字段）。
- **提交**：本地提交，**未推送** Gitee，等人类确认后再 push。

## 2026-11-02 20:18 +08:00 — 推送认证实现到 Gitee（人类指令）

- **产出者**：backend-ai
- **指令来源**：人类「把项目推到 Ver.Wang 上」。
- **推送前检查**：
  1. `git fetch origin Ver.Wang` → 远端 `cc2f456`，本地 `b9c4e3d`，`ahead/behind = 1/0`；
  2. `git merge-base --is-ancestor origin/Ver.Wang HEAD` → 通过，**可快进，无需强推**。
- **凭据处理**：沿用 `oauth2:<token>` + `http.extraHeader` 方式，令牌不进 `.git/config`、不落文件、输出脱敏；remote 仍为裸 URL。
- **推送内容**：`b9c4e3d`（认证实现，27 文件）+ 本日志提交，快进叠加在 `cc2f456` 之上。
- **校验**：推送后 `git rev-parse` 本地与 `origin/Ver.Wang` 一致，`ahead/behind = 0/0`；远端树包含 `backend/app/**`、`tests/**`、`docs/api/10-auth.md`；`.venv`、`*.db`、`.env` 均未入库。

## 2026-11-03 16:46 +08:00 — 接入 JWT 鉴权体系

- **产出者**：backend-ai
- **指令来源**：人类「在现有登录接口基础上，接入 JWT 认证体系」。
- **新增**：
  1. `app/dependencies/auth.py`：`get_current_user` 依赖（`HTTPBearer(auto_error=False)`，缺令牌统一抛业务异常而非 FastAPI 默认 403）。
  2. `app/routers/users.py`：`GET /api/v1/users/me`，作为鉴权链路的第一个落点。
  3. `tests/test_protected.py`：10 个用例。
- **修改**：
  - `app/services/auth.py`：新增 `authenticate_access_token()`（校验 `typ=access` → 查会话 → 查用户），`logout()` 增加 `access_token` 参数。
  - `app/routers/auth.py`：登出时从 `Authorization` 头解析 Bearer（缺失不报错）。
  - `app/models/user_session.py`：`access_jti` 加唯一索引，作为 access 撤销依据。
  - `app/main.py`：挂载 users 路由。
  - `pyproject.toml`：`app/dependencies/*.py` 允许 B008（FastAPI 依赖注入惯例）。
- **设计决策**：
  1. **access 与会话绑定**：不再引入独立黑名单表，登出撤销会话即让 access 立即失效（`20002`）。
  2. 契约 §7 由「不带 Bearer 时只吊销 refresh」修订为「**会话级撤销**」：撤销会话后 refresh 与 access 同时失效。理由：让 access 在登出后继续有效 30 分钟是安全缺陷而非特性。已有用例 `test_logout_revokes_session_even_without_bearer` 固化该行为。
  3. 错误码映射：缺令牌 `20001`（附 `WWW-Authenticate`）、无效/类型不符/已撤销 `20002`、过期 `20003`、禁用 `20006`。
- **验证**：
  1. `pytest -q` → **28 passed**（原 18 + 新增 10）。
  2. `ruff check app tests` → **All checks passed**。
  3. 真实 uvicorn 冒烟 6 项：有效令牌 200（`139****5678`）；无令牌 401/20001 且带 `WWW-Authenticate`；refresh 当 access 401/20002；登出 200 `revoked=1`；登出后原 access 401/20002；openapi 含 `/api/v1/users/me`。
- **已知边界**：刷新轮换后旧 access 在 30 分钟有效期内仍可用（标准行为，会话未撤销）；暂无角色/权限点（管理端接入时再加 `require_roles`）。

## 2026-11-03 20:05 +08:00 — 推送 JWT 鉴权到 Gitee（人类指令）

- **产出者**：backend-ai
- **指令来源**：人类「推到 Ver.Wang」。
- **推送前检查**：`fetch` → 远端 `822b36f`、本地 `8ae71e0`，`ahead/behind = 1/0`；`merge-base --is-ancestor` 通过，**可快进**。
- **凭据处理**：沿用 `oauth2:<token>` + `http.extraHeader`，令牌不落文件、不进 `.git/config`、输出脱敏。
- **推送内容**：`8ae71e0`（JWT 鉴权，13 文件：`dependencies/auth.py`、`routers/users.py`、`tests/test_protected.py` 等）+ 本日志提交。
- **校验**：推送后本地与 `origin/Ver.Wang` 哈希一致、`ahead/behind = 0/0`；远端 47 个文件，新增 4 个源文件；`.env`/`*.db`/`.venv` 命中 0。

## 2026-11-06 — 技术前沿动态数据管线（人类指令）

- **产出者**：backend-ai
- **指令来源**：人类要求「新增一条技术前沿动态数据管线，目标很小但必须真实可用，不许造假数据」。
- **新增**：
  - `app/models/tech_frontier.py`、`alembic/versions/0014_tech_frontier_repos.py`：`tech_frontier_repos` 表，`repo_id` 唯一键。
  - `app/services/tech_frontier.py`、`app/routers/tech_frontier.py`：`GET /api/v1/dashboard/tech-frontier`，返回语言/topic Top N、近 30 天新增仓库数和四字段代表条目。
  - `scripts/tech_frontier/` + `scripts/import_tech_frontier.py` + `scripts/refresh_tech_frontier.py`：离线导入与真实刷新分离；真实刷新含本地缓存、指数退避、403/429 限流等待与过期缓存降级。
  - `data/tech_frontier/stub_repos.json`：2026-11-06 通过真实 GitHub Search API 抓取并固定的 30 条快照（`github_snapshot`），供离线导入/测试。
  - `docs/api/30-tech-frontier.md`、`data/tech_frontier/README.md`：接口契约与运维说明。
- **验证**：
  1. `pytest tests/test_tech_frontier_*.py -q` → **14 passed**（github 5 + import 5 + api 4）。
     全量 `pytest -q` → **198 passed**（含并发会话的 agent/community 用例）。
  2. `ruff check`（改动文件 + 新增测试）→ **All checks passed**。
  3. 本地 SQLite `alembic upgrade head` 成功；离线导入连续执行两次：第一次 inserted=30/updated=0，第二次 inserted=0/updated=30，`total_in_db=30`。
  4. 真实 GitHub API 在 2026-11-06 可达；快照 `total_count=142780`，按 star 取前 30 条，含真实仓库名/语言/star/描述。
- **边界**：固定快照的 star/topics 为 2026-11-06 时刻值，非实时；未认证 Search API 限额约 10 次/分钟；未改 `frontend/`，未改岗位采集脚本，未 push。

## 2026-11-06 — 学习资源库 + URL 参考导入（人类指令）

- **产出者**：backend-ai
- **指令来源**：学习规划页需要参考链接导入；后台必须有自有学习文档；资源不写死，必须保留后台运营；用户角色按 `users.role` 收敛，分类仅计算机类/金融财会类。
- **新增**：
  - `app/models/learning.py`、`alembic/versions/0016_learning_resources.py`：`learning_resources`、`learning_resource_audits`，以及 `users.role`（USER/ADMIN，默认 USER；`status` 语义不变）。
  - `app/learning/{frontmatter,importer,fetch}.py`：front-matter 解析、幂等导入、URL 安全校验/robots/超时/体积/Content-Type/HTML→Markdown 清洗/本地缓存。
  - `app/services/learning.py`、`app/routers/learning.py`、`app/schemas/learning.py`：公开列表/详情/推荐、URL 参考导入、管理员 CRUD/发布/归档/排序/批量导入/审计。
  - `app/services/admin.py`、`scripts/grant_admin.py`：配置驱动管理员绑定；未注册不阻断启动。
  - `data/learning/index.json` + 20 篇自有中文 markdown（计算机类 12 / 金融财会类 8，含并行会话已生成文档）；`scripts/import_learning_resources.py`。
  - `docs/api/32-learning.md`；`00-conventions.md` 补 `70011–70019`；`README.md` 补契约与进度。
- **验证**：
  1. 全量 `pytest -q` → **235 passed**（新增学习资源/管理角色 41 例，含离线 `MockTransport` 抓取桩）。
  2. `ruff check`（新增/改动文件）→ **All checks passed**。
  3. 全新 SQLite `alembic upgrade head` 成功；种子脚本首次 `inserted=20`，重复执行 `skipped=20`（幂等、不覆盖后台编辑）。
- **边界**：未改 `frontend/`（工作区中前端改动为并行会话产物，未纳入本次提交）；未改岗位采集与 AI 脚本；未 push。

## 2026-11-06 — 公测收口（后端底座 + 真链路 + 邀请码/团队招募）

- **产出者**：backend-ai
- **指令来源**：公测收口按第 0/1 段执行；追加邀请码必填与团队招募申请。
- **底座**：启动拒绝多 worker；SQLite WAL + busy_timeout；健康检查扩存储可写；轮转日志（`backend/logs/app.log`）；`scripts/backup_db.py`；注册开关 `REGISTRATION_OPEN`、名额 `BETA_SEAT_LIMIT=1000`、邀请码 `BETA_INVITE_CODES` / `BETA_INVITE_CODES_DISABLED`（错误码 `30010/30011/30012`）。
- **真链路**：社区列表允许作者本人看到自己的 `PENDING` 帖；求职报告 `GET /reports/{id}/files/pdf` 复用简历 xelatex 链路并缓存；学习资源 20 篇导入 → 管理员逐条下架/发布 → 学生列表/详情/推荐 → `example.com` URL 导入成功。
- **团队招募**：迁移 `0017_team_applications`；`POST /team/applications` 公开提交（IP 限流、24h 同联系方式去重、垃圾内容拦截）；`GET/PATCH` 仅 ADMIN；无公开查询；错误码 `11001/11002/11004`。
- **验证**：全量 `pytest` 通过；改动范围 `ruff` 通过；全新 SQLite `alembic upgrade head` 成功；真实 xelatex 生成样例报告 PDF。
- **边界**：未改 `frontend/`；未 push。

## 2026-11-06 — 公开名额状态接口（注册页缺口）

- **产出者**：backend-ai
- **指令来源**：前端注册页需要公开的名额状态，后端补只读接口。
- **产出内容**：
  - `GET /api/v1/auth/registration-status`（无需登录）：返回 `registration_open`、`seat_limit`、`registered_users`、`seats_remaining`、`invite_code_required` 五个聚合字段；不含任何用户明细。
  - `seats_remaining = max(seat_limit - registered_users, 0)`，名额超发不为负；`seat_limit=0`（不限量）时为 `null`。
  - 独立 IP 限流 `registration_status_ip_limiter`（`REGISTRATION_STATUS_IP_LIMIT_PER_MINUTE=60`），与注册/登录/验证码限额互不占用；超限 `429/10004` 带 `Retry-After`。
  - 契约：`docs/api/10-auth.md` §18 + §2/§8/§15；`README.md` 契约对照与进度；`.env.example` 登记新配置。
  - 测试：`tests/test_registration_gate.py` 新增 4 例（公开可读且字段集合固定、关闭+满员、不限量 null、独立限流）。
- **验证**：`pytest backend` 全量通过；`ruff check backend/app backend/tests` All checks passed。
- **PDF 导出错误码核对**：`50002` = 409「报告正在生成中，暂不能导出 PDF」；`50003` = 503「报告生成失败 / 尚未成功生成 / 缺 LaTeX 编译器」；`50001` = 404 报告不存在。前端映射与实现一致。
- **边界**：未改 `frontend/`；未 push。

## 2026-11-08 — 全项目本地环境配置（人类指令）

- **产出者**：环境配置会话（DeepSeek Harness）
- **指令来源**：用户要求「浏览工作区中的整个项目，完成环境配置」；Node 26 兼容问题的处置方式由用户选择「安装 Node 24 LTS 专用于本项目」。
- **产出内容**：
  - 后端：`backend/.venv`（Python 3.13.9）+ `requirements.txt` 全量安装（fastapi 0.162.0 / sqlalchemy 2.1.6 / alembic 1.20.1 / langchain 1.4.7 / pytest 9.2.0 等）。
  - 配置：`backend/.env`（`APP_ENV=local`、SQLite、本机随机 48 字符 `JWT_SECRET`、随机 Fernet `AI_CONFIG_ENCRYPTION_KEY`、CORS 白名单、邀请码、`LATEX_ENGINE` 指向本机 TinyTeX）；`frontend/.env.local`（`VITE_USE_MOCK=false`、代理 `127.0.0.1:8000`）。两者均被 `.gitignore` 忽略。
  - 运行时：Node 24.22.2 LTS 便携版落 `D:\Offer-Pilot\.tools\node24`，专用于本项目、不改系统 PATH。原因：Node 26 内置不可用的全局 `localStorage` 遮蔽 jsdom 注入，导致 40 项前端单测失败。
  - 数据：`backend/app.db` 迁移 `0001 → 0023`；导入岗位 1252（含 1 条 OFFLINE）、市场聚合 88 行、学习资源 28 篇、技术前沿 30 条、岗位技能映射 9 条；`seed_demo_data.py` 演示账号与验证码。
  - 文档：新增 `docs/develop/本地环境配置-2026-11-08.md`（版本矩阵、复现步骤、启动命令、实测结论、踩坑记录、边界与安全提醒）。
- **验证**：
  1. `pytest -q` → **364 passed**；`ruff check .` → All checks passed。
  2. 前端（Node 24）`vitest run` → **98 passed / 14 files**；`npm run build` 通过；`oxlint .` 0 warnings。
  3. 真实链路自检：学号注册 `201`（quota 20）→ 登录 `200` → 模板 4 套 → 创建任务 `202` → `SUCCEEDED` → PDF **52,845 字节**；`seed_demo_resume.py` 输出 `profile_completeness=100，education=2，project=2，skills=8`。
  4. Vite 代理 `http://localhost:5173/api/v1/healthz` → 200（`database.ok` / `storage.ok` / `env=local`）。
- **边界**：未改任何业务代码与依赖清单；未配置 MySQL、短信、COS、真实模型密钥（均需外部资源）；未执行 git 提交与 push。

## 2026-11-08 — 社区帖子点赞（人类指令）

- **产出者**：环境配置 / 社区功能会话（DeepSeek Harness）
- **指令来源**：用户指出「交流社区显示点赞数但没有点赞功能」，要求补实并每实现一个功能推送到 Gitee `Ver.Wang`。
- **产出内容**：
  - 迁移 `0024_community_post_likes`：新增 `community_post_likes`，`(post_id, user_id)` 唯一约束兜底并发重复点赞，`(user_id, created_at)` 索引支撑「我点过赞」查询；不动既有帖子表。
  - 接口：`PUT /api/v1/community/posts/{id}/like` 与 `DELETE .../like`，均为幂等；仅 `PUBLISHED` 帖子可点赞，待审 / 已下架返回 `80006`；列表与详情按当前 Bearer 返回 `likedByMe`。
  - 服务层：点赞先写关系行、插入成功才 `like_count + 1`；取消按删除影响行数决定是否 `-1`，不会重复计数或减成负数；返回以数据库为准的 `{postId, liked, likes}`。
  - 前端：帖子列表与详情新增点赞按钮（乐观更新、失败回滚、未登录走 `requireAuth` 登录提示、键盘可达），接口适配层归一化 `likedByMe`，mock 数据源同口径支持 `PUT/DELETE /like`。
  - 契约：`docs/api/31-community.md` 新增第 6 章「点赞 / 取消点赞」，`likes` 字段改为真实计数并新增 `likedByMe`，从「未实现」边界中移除点赞。
  - 测试：`tests/test_community_likes.py`（5 例：幂等、双人独立、待审不可赞、404、未登录 401）；`src/__tests__/communityLikes.spec.js`（7 例：适配层 + mock 行为）。
- **验证**：
  1. 后端 `pytest -q` → **369 passed**（原 364 + 5）；`ruff check .` All checks passed。
  2. 前端（Node 24）`vitest run` → **105 passed / 15 files**（原 98 + 7）；`oxlint .` 0 告警；`npm run build` 通过。
  3. 真实接口冒烟：登录 → 发帖 `201` → 点赞 `200 {liked:true,likes:1}` → 重复点赞仍 `1` → 详情 / 列表 `likedByMe=true` → 取消 `likes:0` → 重复取消仍 `0`，结果 **PASS**。
- **边界**：未做评论点赞、点赞人列表、点赞频次限流（与社区现状保持一致）；未改动内容审核链路。

## 2026-11-09 — 社区评论点赞（人类指令）

- **产出者**：社区功能会话（DeepSeek Harness）
- **指令来源**：用户要求补实评论点赞，并按约定推送到 Gitee `Ver.Wang`。
- **产出内容**：
  - 迁移 `0025_community_comment_likes`：新增 `community_comment_likes`，`(comment_id, user_id)` 唯一约束兜底并发重复点赞，`(user_id, created_at)` 索引；不改动评论表（点赞数实时聚合）。
  - 接口：`PUT /api/v1/community/comments/{id}/like` 与 `DELETE .../like`，均幂等；评论或所属帖子非 `PUBLISHED` 返回 `80006`，评论不存在返回 `80002`；详情 `replies[]` 返回 `likes` 与 `likedByMe`。
  - 前端：帖子详情每条回复新增点赞按钮（乐观更新、失败回滚、未登录走 `requireAuth`、待审 / 已处置评论只读），接口适配层与 mock 数据源同口径支持 `PUT/DELETE /like`。
  - 契约：`docs/api/31-community.md` 第 6 章拆为 6.1 帖子点赞 / 6.2 评论点赞，补 `replies[].likes`、`replies[].likedByMe` 与 `80002`。
  - 测试：`tests/test_community_comment_likes.py`（5 例：幂等、双人独立、待审不可赞、404、未登录 401）；`src/__tests__/communityCommentLikes.spec.js`（6 例：适配层 + mock 行为）。
- **验证**：
  1. 后端 `pytest -q` → **374 passed**（原 369 + 5）；`ruff check .` All checks passed。
  2. 前端（Node 24）`vitest run` → **111 passed / 16 files**（原 105 + 6）；`oxlint .` 0 告警；`npm run build` 通过。
  3. 真实接口冒烟：发帖 → 评论 → 点赞评论 `1` → 重复点赞仍 `1` → 详情 `likedByMe=true` → 取消 `0` → 重复取消仍 `0`，结果 **PASS**。
  4. 迁移 `0025` 升级到 head 成功。
- **边界**：评论点赞数不冗余存储（详情一次分组聚合）；未做点赞人列表与频次限流；未改动内容审核链路。

## 2026-11-09 — 个人资料城市校验（后端，第一步）

- **产出者**：社区 / 资料功能会话（DeepSeek Harness）
- **指令来源**：用户要求个人资料的城市输入做合理性校验，只接受中国的市，非法时要求重新输入。
- **产出内容**：
  - `backend/data/china_cities.json`：724 条中国城市名单（直辖市、地级市、自治州 / 地区 / 盟、县级市、香港 / 澳门），数据来源 `china-area-data@5.0.1`（MIT，国家统计局行政区划），运行时不联网。
  - `app/core/cities.py`：名单加载与归一化（去首尾空白、可选「市」后缀、`中国香港 / 香港特别行政区` 等别名），`validate_city` 对非法名称抛 `ApiError(10011)`。
  - `app/routers/meta.py`：新增公开只读 `GET /api/v1/meta/cities`，返回 `{cities, count, source_note}`，带 `Cache-Control: public, max-age=86400`。
  - `app/services/profile.py`：`PATCH /api/v1/users/me` 的 `city` 统一校验并落库规范值；空字符串表示清空，未传字段不校验。
  - `app/core/errors.py` 新增错误码 `10011`（422「城市名称无效」）；`00-conventions.md`、`01-user-api.md`、新增 `39-meta.md` 与 README 索引同步。
  - `tests/test_city_validation.py`：名单接口、合法输入归一化、非法输入不落库、空串清空共 4 例。
- **验证**：
  1. 后端 `pytest -q` → **378 passed**（原 374 + 4）；`ruff check .` All checks passed。
  2. 非法输入（`纽约` / `北京上海` / `广阳区` / `上海市浦东新区` / `123`）均返回 `422/10011` 且资料保持原值。
  3. 合法输入归一化：`杭州市 → 杭州`、`香港特别行政区 → 香港`、`昆山市 → 昆山`。
- **边界**：名单为离线快照，区 / 县层级不作为城市接受；名单更新需替换 JSON 并重启服务；下一步补前端输入提示与预校验。

## 2026-11-09 — 个人资料城市输入提示与前端预校验（第二步）

- **产出者**：社区 / 资料功能会话（DeepSeek Harness）
- **指令来源**：继续第一步，为城市输入补前端校验与重新输入提示。
- **产出内容**：
  - `frontend/src/utils/city.js`：去首尾空白 / 压缩空格、港澳别名、可选「市」后缀归一化，自动补全候选过滤（前缀优先，最多 20 条）。
  - `frontend/src/api/meta.js`：`GET /api/v1/meta/cities` 适配层与模块级缓存（失败清缓存、下次重试）。
  - `UserCenterProfilePanel.vue`：城市字段改为 `el-autocomplete`（724 条候选），失焦归一化（`杭州市 → 杭州`），提交前 `validate()` 阻断非法城市并显示「请输入有效的中国城市名称」；新增 `10011` 错误文案；名单加载失败时跳过前端预校验，由服务端兜底。
  - `mocks/index.js` + `mocks/fixtures/china-cities.json`：DEV mock 支持 `/meta/cities`，与后端名单同源生成。
  - `src/__tests__/cityValidation.spec.js`：归一化 / 别名 / 非法值 / 候选过滤 / 名单一致性 / 接口适配共 7 例。
- **验证**：
  1. 前端 `vitest run` → **118 passed / 17 files**（原 111 + 7）；`oxlint .` 0 告警；`npm run build` 通过。
  2. Vite 代理 `GET http://localhost:5173/api/v1/meta/cities` → 200，`count=724`，含「上海」。
  3. 真实接口冒烟：`杭州市 → 杭州`；`纽约` / `上海市浦东新区` → `422/10011` 且资料保持原值；恢复演示账号城市为「上海」。
- **边界**：前端名单仅用于输入提示与预校验，服务端 `validate_city` 仍是最终权威；mock 名单与后端手工同步（改动名单时两处一起更新）。

---

## 2026-11-11 · 平台级 AI 算力 / 更新日志 / 修改密码

- **指令来源**：后端实现平台 AI 算力配置（超管）、公开更新日志、修改密码，不部署、不推远端。
- **产出内容**：
  - 迁移 `0026_platform_ai`：`platform_ai_configs`（单行、密文 + 后四位）、`platform_ai_usage`（用户 + UTC 日聚合）、`platform_ai_config_audits`（只记字段名与脱敏学号）。
  - `app/services/platform_ai.py`：Fernet 加解密、域名白名单、SSRF 探测、全局日预算熔断、Top N 用量；`ai_config.resolve_runtime_config` 加入「用户 key → 平台 key → 100006」优先级，`consume/record_ai_usage` 对无 BYOK 用户改记平台账本。
  - 超管接口 `GET/PUT /admin/ai/platform`、`POST /admin/ai/platform/test`、`GET /admin/ai/platform/usage`（`require_super_admin`）。
  - `GET /changelog` 公开只读，数据来自 `app/data/changelog.json`。
  - `PUT /users/me/password`：Argon2 校验旧密码、强度与注册一致、新旧不同，成功后吊销全部会话；错误码 `30017/30018`。
  - 配置项 `PLATFORM_AI_ALLOWED_HOSTS` / `PLATFORM_AI_DAILY_CALL_LIMIT` / `PLATFORM_AI_DAILY_TOKEN_LIMIT`；错误码 `60009`。
- **验证**：`pytest` 全通过（新增 13 例：权限、加密不回显、优先级、DISABLED、预算、用量、探测、改密、更新日志）；`ruff check .` All checks passed。
- **边界**：未部署、未推送；前端并行开发中，接口路径与字段以 `40-platform-ai.md` / `41-changelog.md` 为准。

---

## 2026-11-11 · 平台级 AI 算力 / 更新日志 / 修改密码

- **指令来源**：后端实现平台 AI 算力配置（超管）、公开更新日志、修改密码，不部署、不推远端。
- **产出内容**：
  - 迁移 `0026_platform_ai`：`platform_ai_configs`（单行、密文 + 后四位）、`platform_ai_usage`（用户 + UTC 日聚合）、`platform_ai_config_audits`（只记字段名与脱敏学号）。
  - `app/services/platform_ai.py`：Fernet 加解密、域名白名单、SSRF 探测、全局日预算熔断、Top N 用量；`ai_config.resolve_runtime_config` 加入「用户 key → 平台 key → 100006」优先级，`consume/record_ai_usage` 对无 BYOK 用户改记平台账本。
  - 超管接口 `GET/PUT /admin/ai/platform`、`POST /admin/ai/platform/test`、`GET /admin/ai/platform/usage`（`require_super_admin`）。
  - `GET /changelog` 公开只读，数据来自 `app/data/changelog.json`。
  - `PUT /users/me/password`：Argon2 校验旧密码、强度与注册一致、新旧不同，成功后吊销全部会话；错误码 `30017/30018`。
  - 配置项 `PLATFORM_AI_ALLOWED_HOSTS` / `PLATFORM_AI_DAILY_CALL_LIMIT` / `PLATFORM_AI_DAILY_TOKEN_LIMIT`；错误码 `60009`。
- **验证**：`pytest` 全通过（新增 13 例：权限、加密不回显、优先级、DISABLED、预算、用量、探测、改密、更新日志）；`ruff check .` All checks passed。
- **边界**：未部署、未推送；前端并行开发中，接口路径与字段以 `40-platform-ai.md` / `41-changelog.md` 为准。
