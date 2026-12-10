# OfferPilot SKILL

把 OfferPilot 已有的三块能力封装成一组稳定的 HTTP API，供脚本、Agent 或外部系统按统一方式调用：

| 能力 | 入口 | 鉴权 | 形态 |
|---|---|---|---|
| 简历生成 | `POST /api/v1/skill/resumes` | 登录用户 | 异步（后台编译 LaTeX → PDF） |
| 诊断报告 | `POST /api/v1/skill/reports` | 登录用户 | 同步（返回即已是 `SUCCEEDED` 或失败） |
| 自动化抓取岗位前沿 | `POST /api/v1/skill/job-frontier/refresh` | 管理员 | 异步（后台运行抓取管道） |

三个接口复用现有后端实现，不是第二套逻辑：

- 简历：[backend/app/services/resume.py](../backend/app/services/resume.py)（队列、幂等、额度、编译、产物）
- 报告：[backend/app/services/report.py](../backend/app/services/report.py)（快照、技能缺口、AI 增强、PDF）
- 抓取：[backend/scripts/job_market/](../backend/scripts/job_market/) 与 [backend/scripts/tech_frontier/](../backend/scripts/tech_frontier/) 的采集 / 标准化 / 聚合 / 入库脚本

接口路由注册在 [backend/app/routers/skill.py](../backend/app/routers/skill.py)，由 `app/main.py` 在
`settings.api_v1_prefix` 下统一挂载，与其它资源接口共用错误信封、鉴权依赖和限流配置。

## 用途

1. **简历生成**：按用户画像、教育 / 项目经历和目标岗位生成中文简历，产出 PDF 与可二次编辑的 `.tex`。
2. **诊断报告**：针对目标岗位输出匹配度、维度评分、技能缺口、行动建议与薪资参考，可导出 PDF。
3. **自动化抓取岗位前沿**：把公开校招岗位（腾讯 / 京东）与 GitHub 技术前沿仓库抓取到本地数据库，
   刷新站内看板与报告数据源，全程只读公开页面、不登录、不投递。

## 安装

技能 API 是后端的一部分，随后端一起部署，不需要单独安装服务。

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Windows
source .venv/bin/activate           # macOS / Linux
pip install -r requirements.txt

cp .env.example .env                # 至少设置 APP_ENV=local 与 JWT_SECRET
alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

启动后确认能力清单：

```bash
curl http://127.0.0.1:8000/api/v1/skill
```

抓取能力依赖两项可选环境变量：

- `GITHUB_TOKEN`：只用于提高 GitHub Search 限流额度，缺省也能运行（约 10 次/分钟）；
- 生成 PDF 需要本机可用的 `xelatex`（TeX Live + Noto CJK 字体），缺失时接口返回可读失败原因。

仓库根目录的 `SKILL/client.py` 是零依赖 Python 客户端，可直接当 CLI 用：

```bash
python SKILL/client.py --base-url http://127.0.0.1:8000 capabilities
```

## 调用方式

### 通用约定

- 所有响应是统一信封：`{"code": 0, "message": "ok", "data": {...}, "request_id": "...", "server_time": "..."}`；
- HTTP 2xx ⟺ `code == 0`；失败时 `code != 0` 且 HTTP 状态为 4xx/5xx，错误码总表见
  [backend/docs/api/00-conventions.md](../backend/docs/api/00-conventions.md)；
- 鉴权头：`Authorization: Bearer <access_token>`；
- 需要登录的接口在缺令牌时返回 `401 / 20001`；管理员接口对普通用户返回 `403 / 20008`。

### 1. 简历生成

```bash
curl -X POST http://127.0.0.1:8000/api/v1/skill/resumes \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: 6f1c2d0e-6b4a-4f7c-9d8e-2a3b4c5d6e7f" \
  -H "Content-Type: application/json" \
  -d '{"title":"我的简历","template_id":"classic","target_job_id":null}'
```

请求参数（`Content-Type: application/json`，未知字段直接 422）：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | 否 | 简历标题，1–50 字，默认「我的简历」 |
| `template_id` | string | 否 | `classic` / `compact` / `academic` / `cjk`，默认 `classic` |
| `target_job_id` | string\|null | 否 | 绑定在招岗位 id，会写入岗位定制内容 |
| `Idempotency-Key`（Header） | string | 是 | 8–64 字符；同键同参返回原任务，不重复扣额度 |

返回（HTTP 202）：

```json
{
  "code": 0,
  "message": "accepted",
  "data": {
    "task_id": "9f2c...",
    "status": "QUEUED",
    "poll_url": "/api/v1/skill/resumes/9f2c...",
    "quota_remaining": 8,
    "resume_quota_mode": "DAILY",
    "resume_free": {"active": false, "ends_at": null}
  }
}
```

轮询与产物：

- `GET /api/v1/skill/resumes/{task_id}` → `data.task`，`status` 取值
  `QUEUED / PROCESSING / SUCCEEDED / FAILED / TIMEOUT / CANCELED`；
- `GET /api/v1/skill/resumes/{task_id}/files/pdf` 与 `.../files/tex` 下载产物。

失败语义：模板不存在 → `422 / 10001`；已有排队或生成中的任务 → `409 / 50007`；
队列已满 → `503 / 50006`；额度用尽 → `429`。

### 2. 诊断报告

```bash
curl -X POST http://127.0.0.1:8000/api/v1/skill/reports \
  -H "Authorization: Bearer $TOKEN" \
  -H "Idempotency-Key: report-2026-12-10-0001" \
  -H "Content-Type: application/json" \
  -d '{"target_job_title":"后端开发工程师","focus":["SKILL_GAP","SALARY"]}'
```

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `target_job_id` | string\|null | 二选一 | 在招岗位 id（优先） |
| `target_job_title` | string\|null | 二选一 | 岗位名称，1–32 字；未传 id 时按名称匹配样本 |
| `focus` | string[] | 否 | `SKILL_GAP` / `SALARY` / `INTERVIEW` / `LEARNING` / `CITY`，最多 5 个 |
| `Idempotency-Key`（Header） | string | 是 | 8–64 字符 |

返回（HTTP 202，`data` 即报告任务摘要）：

```json
{
  "code": 0,
  "message": "accepted",
  "data": {
    "task_id": "8a11...",
    "report_id": "8a11...",
    "status": "SUCCEEDED",
    "poll_after_seconds": 2,
    "poll_url": "/api/v1/skill/reports/8a11...",
    "quota_remaining": 9
  }
}
```

`GET /api/v1/skill/reports/{report_id}` 返回 `data.report`，含 `content.summary`、
`content.match_score`、`content.dimensions`、`content.skill_gaps`、`content.action_plan`、
`content.salary_insight`、`content.citations`、`is_placeholder` 与 `generated_by`。
PDF 下载沿用 `GET /api/v1/reports/{report_id}/files/pdf`。

失败语义：目标岗位缺失或下架 → `404 / 40001`；画像不足 → `422 / 50004`；
生成失败 → `503 / 50003`；当日次数超限 → `429 / 50005`。

### 3. 自动化抓取岗位前沿

```bash
curl -X POST http://127.0.0.1:8000/api/v1/skill/job-frontier/refresh \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"include_jobs":true,"include_tech_frontier":true,"job_sources":["tencent_campus"],"tech_limit":100}'
```

| 字段 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `include_jobs` | bool | `true` | 抓取公开校招岗位并导入 `jobs` 表 |
| `include_tech_frontier` | bool | `true` | 抓取 GitHub 活跃仓库并导入 `tech_frontier_repos` 表 |
| `job_sources` | string[] | `[]` | 岗位来源 id，留空表示全部；可选 `tencent_campus` / `jd_campus` |
| `details_limit` | int\|null | `null` | 只抓前 N 条岗位详情，调试用 |
| `tech_limit` | int | `100` | GitHub 最多采集条数，1–500 |
| `min_stars` | int | `50` | 仓库最低 star 数 |
| `max_pages` | int | `3` | Search API 最多请求页数，1–10 |
| `window_days` | int | `30` | 近期活跃窗口（天） |

返回（HTTP 202）：

```json
{
  "code": 0,
  "message": "accepted",
  "data": {
    "run_id": "3c7d...",
    "kind": "job-frontier",
    "status": "queued",
    "request": {"include_jobs": true, "include_tech_frontier": true, "job_sources": ["tencent_campus"], "...": "..."},
    "steps": {},
    "error": null,
    "created_at": "2026-12-10T15:00:00+00:00",
    "updated_at": "2026-12-10T15:00:00+00:00",
    "poll_url": "/api/v1/skill/job-frontier/refresh/3c7d..."
  }
}
```

`GET /api/v1/skill/job-frontier/refresh/{run_id}` 返回 `data.run`：

- `status`：`queued / running / succeeded / failed`；
- `steps.jobs`：`collect`（各来源采集数量与错误）、`normalize`、`aggregate`、`load`、
  `import`（写入 `jobs` 表的行数与新增数）；单来源失败写入 `collect.errors`，不中断其它来源；
- `steps.tech_frontier`：`inserted` / `updated` / `total_in_db` / `aggregates`（语言与 topic Top N）；
- `error`：有步骤失败时给出失败步骤名；两条链路互相独立，一条失败另一条仍会执行。

失败语义：两项能力都关闭 → `422 / 10001`；来源 id 未登记 → `422 / 10001`；
运行记录不存在或超过 6 小时保留期 → `404 / 10002`。运行状态保存在进程内，
进程重启后旧 `run_id` 不可查询（与简历任务相同的单进程部署前提）。

## 返回字段速查

| 字段 | 出现位置 | 含义 |
|---|---|---|
| `task_id` | 简历 / 报告 | 任务或报告主键，用于轮询与下载 |
| `report_id` | 报告 | 与 `task_id` 相同，便于沿用报告接口 |
| `poll_url` | 三类入口 | 技能前缀下的轮询地址 |
| `quota_remaining` | 简历 / 报告 | 当前剩余生成额度 |
| `run_id` | 抓取 | 抓取运行标识 |
| `steps` | 抓取 | 每个数据管道步骤的结果摘要 |
| `request_id` | 所有响应 | 服务端请求追踪 id，排障时提供 |

## 客户端

`python SKILL/client.py` 支持四个子命令，均输出 JSON：

```bash
python SKILL/client.py --token $TOKEN resume --key resume-0001 --template compact
python SKILL/client.py --token $TOKEN report --key report-0001 --job-title 后端开发工程师 --focus SKILL_GAP
python SKILL/client.py --token $ADMIN_TOKEN refresh --sources tencent_campus --wait 600
```

Python 内直接调用：

```python
from SKILL.client import SkillClient

client = SkillClient("http://127.0.0.1:8000", token="<access_token>")
created = client.create_resume(idempotency_key="resume-0001", template_id="classic")
task = client.wait_resume(created["task_id"], timeout=180)
print(task["status"], task["artifacts"])
```

## 相关文件

| 文件 | 作用 |
|---|---|
| [backend/app/routers/skill.py](../backend/app/routers/skill.py) | 路由、鉴权、参数校验 |
| [backend/app/services/skill.py](../backend/app/services/skill.py) | 抓取运行记录与后台执行 |
| [backend/app/schemas/skill.py](../backend/app/schemas/skill.py) | 抓取请求模型 |
| [backend/tests/test_skill_api.py](../backend/tests/test_skill_api.py) | 接口测试（能力清单、鉴权、委托、运行状态） |
| [SKILL/client.py](client.py) | 零依赖客户端 / CLI |
| [SKILL/REFERENCE-AUDIT.md](REFERENCE-AUDIT.md) | 与参考仓库的同源核查记录 |
