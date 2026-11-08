# 简历生成接口契约（异步 LaTeX 编译）

> 以代码实际实现为准。路由见 `app/routers/resumes.py`、`app/routers/resume_templates.py`；
> 服务见 `app/services/resume.py`、`app/services/resume_templates.py`。

## 1. 流程

```
POST /api/v1/resumes (202, QUEUED)  →  GET /resumes/{task_id} 轮询
                                      →  GET /resumes/{task_id}/files/pdf|tex 下载
```

- 创建请求只落任务并扣额度，**立即返回**；编译在响应之后的 BackgroundTasks 内执行。
- 状态机：`QUEUED → PROCESSING → SUCCEEDED / FAILED / TIMEOUT`。
  `QUEUED` = 排队中（前端显示「排队中」），`PROCESSING` = 已拿到编译槽位、正在生成
  （前端显示「生成中」）。全局并发槽位与排队参数见第 7 节。
- 新用户注册后 14 天内简历生成免费、不扣额度（详见第 7 节）。
- 编译在子进程（`xelatex` / `lualatex`，参数列表调用、无 shell）中执行，通过
  `asyncio.to_thread` 提交，不阻塞事件循环；超时由 `LATEX_COMPILE_TIMEOUT_SECONDS` 控制（默认 60s）。
- 成功后同时产出 **PDF 与 .tex**；失败/超时会清理临时目录。

## 2. 模板列表（公开）

`GET /api/v1/resume-templates`（无需登录）

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "templates": [
      {
        "template_id": "classic",
        "name": "经典单栏",
        "scenario": "通用投递 / 互联网与金融岗位",
        "description": "单栏、留白适中，适合大多数校招与实习投递。",
        "preview_url": null,
        "recommended": true,
        "columns": 1
      }
    ]
  }
}
```

内置 4 个模板：`classic`（经典单栏）、`compact`（双栏紧凑）、`academic`（学术型）、
`cjk`（中文优化版）。模板参数直接驱动 `.tex` 生成，不是纯元数据。

## 3. 创建任务

`POST /api/v1/resumes`，需要 Bearer；**必须带 `Idempotency-Key`**（8–64 字符）。

请求：

```json
{ "title": "我的简历", "template_id": "compact", "target_job_id": null }
```

响应 `202`：

```json
{
  "code": 0,
  "message": "accepted",
  "data": {
    "task_id": "9f0c…",
    "status": "QUEUED",
    "poll_url": "/api/v1/resumes/9f0c…",
    "quota_remaining": 19,
    "resume_quota_mode": "QUOTA",
    "resume_free": { "active": false, "ends_at": null, "window_days": 14 }
  }
}
```

- 同 `user_id + Idempotency-Key` 重复提交：返回原任务、不重复扣额度；
  若 `title/target_job_id/template_id` 与首次不一致 → `10005`。
- **同用户只允许 1 个 `QUEUED`/`PROCESSING` 任务**：同参（`title/target_job_id/template_id`）
  直接返回原任务、不重复扣额度；不同参 → `409 / 50007`。
- 未知 `template_id` → `422 / 10001`。「简历模板不存在」。
- 额度不足 → `429 / 50005`。
- 全局排队已满（`QUEUED` 数达到 `RESUME_QUEUE_MAX_PENDING`）→ `503 / 50006`，
  响应头带 `Retry-After: 30`；此时不落任务、不扣额度。
- `resume_quota_mode`：`UNLIMITED`（不限次数）/ `FREE_WINDOW`（新人简历免费期内不限次数，
  **前端不要显示「已消耗 N 次」**）/ `QUOTA`（按 `quota_remaining` 展示）。
  `quota_remaining` 始终是共享额度池的真实余额；免费窗口内不扣减、保持不变，
  不能据此反推消耗次数。免费窗口**只作用于简历生成**，求职报告仍正常扣额度。

## 4. 查询任务

`GET /api/v1/resumes/{task_id}`，需要 Bearer，仅本人任务。

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "task": {
      "task_id": "9f0c…",
      "status": "SUCCEEDED",
      "title": "我的简历",
      "template": "compact",
      "target_job_id": null,
      "error": null,
      "created_at": "2026-11-05T02:00:00+00:00",
      "completed_at": "2026-11-05T02:00:12+00:00",
      "artifacts": [
        {
          "file_type": "PDF",
          "mime_type": "application/pdf",
          "size_bytes": 3210,
          "sha256": "…",
          "download_url": "/api/v1/resumes/9f0c…/files/pdf"
        },
        {
          "file_type": "TEX",
          "mime_type": "application/x-tex",
          "size_bytes": 1180,
          "sha256": "…",
          "download_url": "/api/v1/resumes/9f0c…/files/tex"
        }
      ]
    }
  }
}
```

`error` 为结构化可读错误（编译失败时）：

```json
{
  "code": "LATEX_SYNTAX_ERROR",
  "message": "简历内容存在 LaTeX 语法错误（第 12 行），请检查填写内容",
  "retryable": false,
  "line": 12
}
```

错误码（任务内，不是 HTTP 错误码）：

| code | 含义 | 可重试 |
|---|---|---|
| `LATEX_ENGINE_MISSING` | 服务器未安装 LaTeX 编译器 | 否 |
| `LATEX_FONT_MISSING` | 缺少中文字体 | 否 |
| `LATEX_SYNTAX_ERROR` | 模板语法错误（附行号） | 否 |
| `LATEX_COMPILE_FAILED` | 其他编译失败 | 是 |
| `LATEX_TIMEOUT` | 超过编译超时（状态为 TIMEOUT） | 是 |
| `RESUME_QUEUE_TIMEOUT` | 排队等待超过 `RESUME_QUEUE_MAX_WAIT_SECONDS`（状态为 FAILED） | 是 |
| `RESUME_GENERATION_FAILED` | 生成阶段兜底失败 | 是 |
| `RESUME_TASK_INTERRUPTED` | 进程重启导致排队/执行中的任务丢失（状态为 FAILED） | 是 |

## 5. 下载产物

`GET /api/v1/resumes/{task_id}/files/pdf`、`GET /api/v1/resumes/{task_id}/files/tex`

- 鉴权：Bearer，仅任务归属人；直接返回文件流（非签名 URL），`Content-Disposition`
  文件名固定为 `resume.pdf` / `resume.tex`，`Cache-Control: private, no-store`。
- 任务未完成 → `409 / 10003`；任务不存在或不属于当前用户 → `404 / 10002`。

## 6. 部署与资源代价

- 本机若未安装 TeX Live，可用绝对路径指向伪编译器脚本验证三条路径
  （`tests/test_resume_compile.py` 覆盖成功 / 字体缺失 / 语法错误 / 超时）。
- 真实环境必须提供带 `xelatex` + `xeCJK` + 中文字体的镜像；slim TeX Live 约 **300MB+**，
  冷启动会明显变慢，建议预构建镜像并使用独立编译服务/队列。
- 当前背景任务与**并发闸门**都在 Web 进程内：进程重启会丢失 `QUEUED` 任务，
  多实例部署也不会自动分发/共享并发额度。上线前需替换为队列 + 独立 worker（已标注 TODO）。
  因此公测必须保持单 worker（`uvicorn` 单进程）。
- **启动兜底（2026-11-05）**：应用启动时会把残留的 `QUEUED` / `PROCESSING` 统一标记为
  `FAILED`，`error.code="RESUME_TASK_INTERRUPTED"`、`retryable=true`，避免前端无限轮询。
  接入带 lease/ack 的真队列后，可删除 `recover_interrupted_tasks()` 及其启动调用。
- 产物当前落 `ARTIFACT_STORAGE_DIR`（本地开发）；生产必须替换为 COS，数据库只存相对 `object_key`。

## 7. 新人免费窗口与排队参数（2026-11-08）

### 7.1 免费窗口

| 配置 | 默认 | 说明 |
|---|---|---|
| `RESUME_FREE_WINDOW_DAYS` | `14` | 注册后 N 天简历生成免费；`0` 关闭窗口 |

- **计算口径**：`now < users.created_at + N 天`，按注册时刻起算、精确到秒，含第 N 天；
  第 N 天结束后自动回到原有扣减逻辑，无需定时任务。
- **不做每日次数限制**：窗口内可多次免费生成。
- **只作用于简历生成**：求职报告等其他消耗额度的场景仍正常扣减。
- 免费期内 `POST /resumes`、`GET /users/me/quota`、`GET /users/me`、登录/注册响应中的
  `resume_quota_mode` 均为 `FREE_WINDOW`；前端据此展示「新人免费期内不限次」，
  不要显示「已消耗 N 次」。
- `resume_free.ends_at` 为 ISO 时间（UTC），窗口未生效时为 `null`；`window_days` 便于前端展示文案。

### 7.2 排队与并发

| 配置 | 默认 | 说明 |
|---|---|---|
| `RESUME_COMPILE_MAX_CONCURRENCY` | `2` | 全局同时编译数；每 1 个名额约占用 1 核 + 150–300MB 内存 |
| `RESUME_QUEUE_MAX_PENDING` | `10` | 全局 `QUEUED` 上限；达到后新请求返回 `503 / 50006` |
| `RESUME_QUEUE_MAX_WAIT_SECONDS` | `120` | 单任务排队最长等待；超时任务 `FAILED` + `RESUME_QUEUE_TIMEOUT` |

调参建议（2C4G 单 worker）：

- 内存紧张或机器同时跑 MySQL/其他服务时，把并发调到 `1`；CPU 空闲、内存充足可保持 `2`。
- `RESUME_COMPILE_MAX_CONCURRENCY` 不建议超过 CPU 核数；xelatex 是单线程子进程，
  但单份简历峰值内存约 150–300MB，2C4G 下并发 2 已接近安全上限。
- `RESUME_QUEUE_MAX_PENDING` 控制「等待人数」：排满后直接 503，比让请求长时间挂起更可控。
- `RESUME_QUEUE_MAX_WAIT_SECONDS` 建议与「单份编译耗时 × 排队深度 / 并发数」匹配：
  默认 120s 可覆盖约 2 个并发 × 10 个排队 × 单份 24s 的极端情况；
  若线上单份编译更慢，可同步调大，但前端应在 `FAILED` 后提供重试入口。
- 排队/并发状态都在进程内，**多 worker 会各自计数**，因此公测限制单 worker。
- `50006` / `50007` 在创建阶段拒绝，**不落任务、不扣额度**；`RESUME_QUEUE_TIMEOUT`
  发生在任务已创建之后，沿用「创建即扣减」语义（与编译失败一致），当前不自动退还额度。

