# 现场演示脚本与链路真实状态

> 适用范围：OfferPilot 演示环境（前端 `frontend/`，后端只读对接，不改 `backend/`）。
> 更新日期：2026-11-05
> 结论先行：**六步已在真实模式实测走通**（2026-11-05，本机后端 + TeXLive 2026）。注册约 1.2s、登录约 0.14s、画像保存约 0.02s、模板列表约 0.002s、生成约 2.0s、PDF/.tex 下载约 0.03s。**唯一未达预期的是简历正文**：演示库里没有教育/项目/技能数据，PDF 只有抬头行（不是空白页），详见 1.1 节。mock 模式仍可完整演示。

---

## 一、演示链路真实状态

| 步骤 | 现场状态 | 真实原因 | 现场怎么处理 |
| --- | --- | --- | --- |
| 注册 | **实测通过**（201） | 公测学号通道：`POST /auth/register`（`method=student_id`）201 直接返回 `user + tokens`；学号正则来自 `constants/register.js`（`VITE_STUDENT_ID_PATTERN`，缺省与后端一致） | 直接用学号注册；成功自动登录并回跳。连续注册会触发 `10004`（HTTP 429）限流，**换个学号也不行，是 IP 级**，等窗口过去再试 |
| 登录 | **实测通过**（200，136 ms） | 页面按账号形态提交：纯数字学号走 `student_id`，否则走 `phone`；读取 `tokens.access_token` | 学号用户必须用学号登录；错误密码显示「账号或密码错误」 |
| 填画像 | **实测通过**（GET 10 ms / PATCH 20 ms） | 个人中心资料表单接 `GET/PATCH /users/me`（只提交变化字段）；mock 模式由同路径拦截返回样本 | 修改后点「保存」出现「资料已保存」；失败保留输入并显示可读原因 |
| 选模板 | **实测通过**（2 ms，4 个模板） | `GET /resume-templates` 返回 `data.templates[]`（`classic/compact/academic/cjk`）；`preview_url` 为 `null`，卡片用版式骨架占位 | 直接点选模板卡片，选中态为整圈描边 + 勾选 |
| 生成简历 | **实测通过**（202 → SUCCEEDED，约 2.0s） | `POST /resumes`（Header `Idempotency-Key`）返回 202 → 前端轮询 `GET /resumes/{task_id}`；实测 2 次 PROCESSING 后 SUCCEEDED | 选模板后点「生成简历」；失败点「重试」（新幂等键，不会重复扣额度） |
| 下载 PDF / .tex | **实测通过**（PDF 9145 B / TEX 572 B） | `GET /resumes/{task_id}/files/{pdf\|tex}` 返回文件流；前端带 Bearer 下载为 Blob | 生成完成后点右上角「下载 .tex」「导出 PDF」；本次 PDF 用 `pdftotext` 抽出中文抬头，确认非空白页 |

**一句话口径**：六步已在真实模式实测走通（简历正文内容有缺口，见 1.1）；网络/后端异常时切 mock 端口继续演示。

### 1.1 真实模式端到端实跑记录（2026-11-05）

**后端启动参数（本机实测可用）**

```powershell
cd d:\OfferPilot\backend
$env:APP_ENV='local'
$env:JWT_SECRET='dev-only-insecure-secret-change-me-32bytes!'   # 任意 ≥32 位，仅本机
$env:REGISTRATION_MODE='student_id'                             # 默认 sms，必须切换，否则注册报 30006
$env:DATABASE_URL='sqlite+aiosqlite:///D:/OfferPilot/backend/app.db'  # 指向已导入岗位的库
$env:ARTIFACT_STORAGE_DIR='storage'
$env:LATEX_ENGINE='xelatex'
& .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

**前端（真实模式）**

```powershell
cd d:\OfferPilot\frontend
$env:VITE_USE_MOCK='false'
$env:VITE_API_PROXY_TARGET='http://127.0.0.1:8000'
npm run dev -- --port 5174 --strictPort
```

**数据准备注意**

- 本机 `backend/app.db` 仍是旧鉴权库（3 张表，无 `jobs`）。本次实跑另建独立 `.e2e/app.db`，用 `scripts/import_jobs_samples.py` + `scripts/import_market_stats.py` 导入 1245 条岗位与统计后验证；原 `app.db` 未改动。
- 现场启动前确认 `DATABASE_URL` 指向的库 `jobs` 表有数据：`/jobs.total` 与 `/dashboard.published_jobs` 应一致（本次均为 1245）。

**逐步实测结果**

| 步骤 | 界面实际表现 | 接口 / 耗时 |
| --- | --- | --- |
| 注册 | 填学号 2026110502、密码 OfferPilot2026、昵称留空、勾选协议 → 约 1.2s 后 toast「注册成功，已自动登录」，跳首页，本地存有令牌 | `POST /auth/register` 201（UI 含跳转约 1.2s） |
| 登录 | 学号 + 密码 → toast「登录成功」并跳首页；错误密码 → 「账号或密码错误」 | `POST /auth/login` 200，136 ms |
| 画像保存 | 改昵称/学校/专业/毕业年份/城市/目标岗位 → toast「资料已保存」，输入保留 | `GET /users/me` 10 ms；`PATCH /users/me` 20 ms |
| 选模板 | 4 张卡（经典单栏 / 双栏紧凑 / 学术型 / 中文优化版），点第二张后整圈描边 + 勾选；缩略图为骨架占位 | `GET /resume-templates` 200，2 ms，`preview_url=null` |
| 生成简历 | 选「双栏紧凑」→ 进度提示 → 约 3.5s 内 toast「简历生成完成，PDF 与 .tex 已就绪」，右上角两个下载按钮由禁用转可用 | 202 in 15 ms → 轮询 PROCESSING ×2 → SUCCEEDED，约 2.0s |
| 下载 PDF/.tex | 「下载 .tex」「导出 PDF」均发起文件请求 | PDF 200，9145 B；TEX 200，572 B |

**文件真实性核验**

- PDF 用 `pdftotext -layout` 抽出：`联调同学 / 上海财经大学·计算机科学与技术·本科·杭州`，确认不是空白页。
- `.tex` 为完整可编译 LaTeX：`xeCJK` + `simsun.ttc` + `multicols`（双栏模板），内容与 PDF 一致。
- 本机 TeXLive 2026 可用：`C:\texlive\2026\bin\windows\xelatex.exe`；`LATEX_ENGINE=xelatex` 编译成功，无缺字体报错。

**真实模式暴露、已修复的前端 bug**

1. 个人中心资料面板真实模式白屏：模板引用了未定义的 `profile`，渲染抛 `Cannot read properties of undefined (reading 'studentId')`。已改为 `computed(() => props.center?.profile || {})`，保存流程恢复（mock 模式因 fixture 字段齐全未暴露）。
2. 额度卡显示 `20 / — 次`：真实模式只有 `quota_remaining`，没有 total。无 total 时改为「20 次可用」。
3. 真实模式登录页仍展示「开发模式 · 演示账号」入口，现场点「填入演示账号」会拿到不存在的凭据。改为仅 `DEV && mock` 时加载，真实模式不再出现。

**未解决的内容缺口（不阻塞链路，但影响观感）**

- 生成简历正文只有抬头：`/users/me` 只覆盖学校/专业/学历/毕业年份/城市，教育经历、项目、技能分别走 `educations`、`projects`、`PUT /users/me/skills`；前端目前没有这些子资源的录入入口，种子脚本也没有对应数据。因此 PDF 不是空白页，但只有一行抬头。演示前需后端补种子数据，或后续补前端录入入口（本轮未新增，避免超出范围）。

**错误码实测**

| 场景 | 实际结果 |
| --- | --- |
| 连续注册 | `10004` / HTTP 429「请求过于频繁，请稍后重试」，前端显示「操作过于频繁，请稍后再试」；**IP 级限流，换学号无效**，需等窗口 |
| 登录密码错误 | 401，前端显示「账号或密码错误」 |
| 学号格式 / 密码策略 / 未勾协议 | 前端拦截，三条不同文案：「学号格式不正确…」「密码需 8–64 位…」「请先阅读并同意…」 |
| 30008（已注册或不在名单） | 本轮未再观测：重复注册被 IP 级 `10004` 限流挡在前面；代码按合并文案实现 |

---

## 二、现场演示脚本

### 0. 开场准备（提前 10 分钟）

**路径 A：mock UI 演示（稳定优先）**

```powershell
cd d:\OfferPilot\frontend
npm run dev
# 浏览器打开 http://localhost:5173
```

- 默认为 mock 模式（`VITE_USE_MOCK` 未设为 `false`），全部页面有样本数据，不依赖后端。
- 用途：完整演示六步链路（mock 注册/登录/画像/模板/生成/下载全部可跑）。

**路径 B：真实后端（推荐，六步全通）**

```powershell
# 终端 1：后端（由后端同学启动，默认 8000）
# 终端 2：前端真实模式
cd d:\OfferPilot\frontend
$env:VITE_USE_MOCK="false"; npm run dev -- --port 5174
# 浏览器打开 http://localhost:5174
```

- `vite.config.js` 已配置 `/api/v1` 代理，默认指向 `http://127.0.0.1:8000`；可用 `VITE_API_PROXY_TARGET` 覆盖。
- 用途：证明注册、画像保存、模板、异步生成与文件下载全部走真实接口。

**清空状态（每次演示前）**

1. 打开浏览器开发者工具 → Application → Local Storage → 删除 `offerpilot_token` 与 `offerpilot_user`。
2. 或在 Console 执行：`localStorage.removeItem('offerpilot_token'); localStorage.removeItem('offerpilot_user'); location.reload()`。
3. 确认页面右上角为未登录状态（访客可浏览）。

### 1. 注册与登录（约 40 秒）

- 打开 `/login`，点「还没有账号？用学号注册」进入 `/register`。
- mock 路径：学号填任意符合规则的数字（学号以 `0000` 结尾会演示「已注册/不在名单」错误，密码需 8–64 位且含字母和数字）。
- 真实路径：填后端可用学号 + 符合策略的密码，勾选同意协议。
- **预期**：注册成功自动登录并回跳；失败按错误类型显示不同文案（格式 / 密码策略 / 已注册或不在名单 / 通道未开放）。
- **失败兜底**：切回 `/login`，学号用户必须选「学号」形态登录（页面按纯数字自动识别）。

### 2. 看板与首页统计（约 40 秒）

- 打开 `/dashboard`。
- **预期**：
  - 指标卡数值来自接口；平均薪资显示「来源未公开」。
  - 来源条完全由 `market_meta` 渲染（样本量、统计日期、来源）；副行说明样本只覆盖接口返回的公司范围，不代表全市场。
  - 若聚合统计表未导入（`market_meta.source="jobs"` / 无 `stat_date`），来源条显示「数据待更新」，不展示样本量与日期。
  - 列表为 0 条时区分两种空态：「岗位样本尚未导入」与「当前筛选下暂无记录」（后者提供「清除全部筛选」）。
  - 排序旁小字：部分岗位发布时间为采集时间回退值，非真实发布日期。
- **失败**：显示「数据源不可用」+「重试」；不会出现 0 条统计或空白表格。

### 3. 个人中心（约 30 秒）

- 打开 `/user-center` → 「资料」Tab。
- **预期**：真实模式加载 `GET /users/me`；修改字段后点「保存」，成功 toast「资料已保存」。
- **失败**：输入保留，面板内显示可读原因（字段格式 / 资料不完整 / 频率限制），不回退成统一「保存失败」。

### 4. 简历页：选模板 → 生成 → 下载（约 60 秒）

- 打开 `/resume-layout`。
- 选择模板卡片（推荐标记的 `classic` 默认选中）。
- 点右上角「生成简历」：预期出现进度条与「排队中 / 生成中 / 已完成」、已等待秒数与状态查询次数。
- 成功后右上角「下载 .tex」「导出 PDF」两个按钮可用，各点一次确认文件下载。
- **失败**：显示后端 `error.message` 可读原因 + 「重试」按钮；不会无限转圈（60 秒上限后给超时提示）。
- **说明**：真实模式下简历预览样本为空是正常的（后端暂无预览接口），不影响模板选择、生成与下载。

### 5. 结束语（备用口径）

> 岗位统计样本范围与统计日期以看板来源条实时显示为准，只代表来源公司的岗位结构，不代表全市场；薪资字段来源未公开，我们没有做估算。注册、登录、画像保存、模板选择、异步生成与 PDF/.tex 下载均已接通真实接口。

---

## 三、后端不可用时的兜底（三种现场故障）

| 故障 | 现场表现 | 一句话操作 | 备用路径 |
| --- | --- | --- | --- |
| **现场网络断开** | 页面提示「网络异常，请检查本地服务是否启动」或「数据源不可用」 | 立即停止依赖后端的操作，把浏览器切到已提前启动的 mock 端口 `http://localhost:5173` | 路径 A：mock UI 演示；注册/登录/画像/模板/生成/下载全部可跑 |
| **后端 502 / 500** | 页面显示「数据源不可用」+「重试」，登录/注册页面显示可读错误，不会白屏 | 先点一次「重试」；仍失败则切到 mock 端口，不在现场排查后端 | 路径 A：mock UI 演示；说明真实接口当前不可用，统计口径以来源条为准 |
| **接口超时（>10s）** | 请求层 10 秒中止，页面显示「请求超时，请检查网络后重试」；生成轮询连续失败 3 次后给可读失败与重试 | 不再连续重试；切到 mock 端口继续演示 | 路径 A：mock UI 演示；必要时只讲静态简历版式 |

> 现场建议同时保留两个前端进程：`5173`（mock，备用）与 `5174`（真实模式）。故障时只切换浏览器端口，不改代码、不重启。

---

## 四、看板切换结果

- `frontend/src/api/market.js` 归一化层：
  - `market_meta.source` 只认 `tencent_campus / jd_campus`；未知 code 不直接展示；
  - 存在 `stat_date` 且命中数据集来源才视为可用；`source="jobs"` 或无 `stat_date` → 回退态，页面显示「数据待更新」，不展示样本量与日期；
  - 文案完全由接口生成，不再写死样本量/日期；`source_note` 也来自接口；
  - `metrics.average_salary` 为 `null` 或 `<=0` 时显示「来源未公开」。
- `getMarketOverview()` 读 `GET /api/v1/dashboard`；`getDashboard()` 真实模式读 `GET /api/v1/jobs`（`q / page / page_size / sort`），mock 模式继续读 fixtures。
- 真实模式下隐藏后端不支持的「岗位/技能/热门」分段与标签筛选；不提供薪资/行业筛选控件（字段全为 null）；排序只提供「最新发布 / 缺口数量」并附采集时间说明。
- 0 结果细分：数据源不可用 / 岗位样本尚未导入 / 当前筛选下暂无记录（带「清除全部筛选」）。
- mock fixture 的 `dashboard.json` 同步改为 `tencent_campus,jd_campus`，便于 mock 下验证来源条。

---

## 五、需要后端配合的清单

| # | 事项 | 现状 / 前端已做 | 需要后端确认或提供 |
| --- | --- | --- | --- |
| 1 | 注册学号通道 | 前端已接 `POST /auth/register`，错误按 30004/30006/30007/30008/30009/10004 分类 | **已实测**：本地 `REGISTRATION_MODE=student_id` + 无白名单时可直接注册；仍需后端确认公测白名单与测试学号；注册是 IP 级限流（5 次/窗口），连续失败会得到 10004 |
| 2 | 登录身份 | 前端按纯数字（学号）/其他（手机号）分别提交 `student_id` / `phone` | 确认邮箱登录是否加入契约（当前无） |
| 3 | 模板列表 | 前端已接 `GET /resume-templates` → `data.templates[]` | **已实测** 4 个模板、`preview_url` 恒 `null`；确认何时提供预览静态资源 |
| 4 | 生成任务 | 前端已接 `POST /resumes`（`Idempotency-Key`）并轮询 `GET /resumes/{task_id}` | **已实测**本机生成约 2.0s（202 → 2 次 PROCESSING → SUCCEEDED）；需后端确认其他环境耗时分布 |
| 5 | 文件下载 | 前端已接 `GET /resumes/{task_id}/files/{pdf\|tex}` 文件流 | **已实测** PDF 9145 B / TEX 572 B 均为 200；仍需确认 `Content-Disposition` 文件名与 409/404 错误信封 |
| 6 | 采集来源 | 前端来源条完全由 `market_meta` 渲染；回退态显示「数据待更新」 | **已实测** `source=tencent_campus,jd_campus`、`stat_date=2026-11-04`；回退路径仍待后端造数验证 |
| 7 | 薪资空值 | 前端把 `null/<=0` 显示为「来源未公开」 | **已实测**真实岗位薪资全为 `null`，页面显示「来源未公开」；确认后端保持返回 `null` 而非 0 |
| 8 | 岗位列表 | 前端已接 `GET /jobs`；真实模式默认 `sort=-published_at` | **已实测** `total=1245`，`published_at` 全为 2026-11-04（采集回退值）；需后端确认回退范围 |
| 9 | 画像字段 | 前端已接 `GET/PATCH /users/me`（无 `email`，不提交） | 确认是否需要 `email`；`skills` 走 `PUT /users/me/skills` 是否本期需要（**简历正文缺口的关键**） |
| 10 | 岗位详情原文 | 前端详情已接 `GET /jobs/{id}`，原文为空时显示结构化字段与「岗位原文未采集」 | **已实测** `description/requirements` 为空串，详情显示公司/城市/学历/招聘人数/专业/技能（含等级）；确认是否补采原文 |

---

## 六、验证记录

- `npm run build`：通过（3470 modules）。
- `npx oxlint .`：0 warnings / 0 errors（74 个文件）。
- `npx vitest run`：2 个测试文件 / 5 个用例全部通过。
- **真实模式端到端（2026-11-05）**：本机 uvicorn 8000 + Vite 5174（`VITE_USE_MOCK=false`），代理 `/api/v1` 直通；
  注册 → 自动登录 → 画像保存 → 模板 → 生成（约 2.0s）→ PDF/.tex 下载全部成功；PDF 用 `pdftotext` 验证非空白。
- 注册/登录错误：学号格式、密码策略、未勾协议由前端分别提示；后端登录失败显示「账号或密码错误」；连续注册触发 `10004`（429）限流。
- 看板真实接口：来源条按 `market_meta` 渲染（1245 条 / 2026-11-04 均来自接口）；0 结果区分「样本未导入 / 筛选无记录」并带「清除全部筛选」。
- 岗位详情：原文为空时展示结构化字段 + 「岗位原文未采集，仅展示结构化要求。」
- 简历链路：mock 与真实模式均可完成模板 → 生成轮询 → PDF/.tex 下载；真实模式正文目前只有抬头（缺教育/项目/技能数据）。
