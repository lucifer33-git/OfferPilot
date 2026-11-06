# 技术前沿动态数据（GitHub 公开仓库）

服务于看板「技术前沿动态」模块。管线只采集仓库级公开元数据，不做投递、不采集个人信息。

## 目录

```
backend/data/tech_frontier/
├── stub_repos.json          # 固定快照（仓库内提交，离线导入默认读取）
├── README.md                # 本文件
├── cache/                   # 在线刷新缓存（运行时生成，不应提交）
└── snapshots/               # 在线刷新快照（运行时生成，不应提交）
```

`stub_repos.json` 是 2026-11-06 通过真实 GitHub Search API 抓取并固定下来的快照
（`source=github_snapshot`，30 条），用于离线演示与测试；它不是实时数据，
接口会用 `refreshed_at` 和 `source_note` 明确标注。

## 表与唯一键

- 表：`tech_frontier_repos`（迁移 `0014_tech_frontier_repos.py`）
- 唯一键：`repo_id`（GitHub 仓库数字 id），改名/转移后仍然稳定
- 导入策略：存在则更新字段，不存在则插入；重复导入不会产生重复行
- 时间：数据库存 UTC naive；接口展示 +08:00

## 离线导入（不访问网络）

```powershell
# 在 backend 目录、已配置 .env（至少 APP_ENV/JWT_SECRET/DATABASE_URL）后执行
.\.venv\Scripts\python.exe scripts\import_tech_frontier.py
.\.venv\Scripts\python.exe scripts\import_tech_frontier.py --limit 20
.\.venv\Scripts\python.exe scripts\import_tech_frontier.py --limit 20 --dry-run
```

参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `--file` | `data/tech_frontier/stub_repos.json` | 快照 JSON |
| `--limit` | 100 | 最多导入条数 |
| `--top-n` | 10 | 语言/topic 聚合 Top N |
| `--window-days` | 30 | 新增仓库统计窗口 |
| `--dry-run` | 关闭 | 只校验/聚合，不写库，不连数据库 |

脚本输出 JSON 摘要，含 `inserted` / `updated` / `total_in_db` / `aggregates`，便于运维核对。

## 一次性真实刷新（访问 GitHub 公开 API）

```powershell
# 默认：近 30 天、star≥50、最多 100 条、最多 3 页
.\.venv\Scripts\python.exe scripts\refresh_tech_frontier.py

# 指定条数上限、提高热度阈值、只看 2 页
.\.venv\Scripts\python.exe scripts\refresh_tech_frontier.py `
    --limit 60 --min-stars 100 --max-pages 2

# 只抓取并写快照，不写数据库
.\.venv\Scripts\python.exe scripts\refresh_tech_frontier.py --skip-import

# 重新生成仓库内固定快照（不建议随手覆盖，除非确认要更新演示数据）
.\.venv\Scripts\python.exe scripts\refresh_tech_frontier.py `
    --limit 30 --min-stars 50 --max-pages 2 `
    --skip-import --source-label github_snapshot `
    --output data/tech_frontier/stub_repos.json
```

主要参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `--limit` | 100 | 最多采集条数 |
| `--min-stars` | 50 | 最低 star 数 |
| `--per-page` | 50 | Search API 每页条数（1–100） |
| `--max-pages` | 3 | 最多请求页数 |
| `--window-days` | 30 | `pushed:>=今天-30d` 的活跃窗口 |
| `--since` | 自动 | 手动指定活跃起始日（`YYYY-MM-DD`） |
| `--cache-dir` | `data/tech_frontier/cache` | 本地缓存目录 |
| `--cache-ttl-seconds` | 21600 | 缓存有效期（6 小时） |
| `--no-cache` | 关闭 | 禁用缓存 |
| `--max-wait` | 90 | 限流时最长等待秒数 |
| `--timeout` | 20 | 单次请求超时秒数 |
| `--retries` | 3 | 网络失败重试次数 |
| `--output` | `data/tech_frontier/snapshots/latest.json` | 快照输出 |
| `--source-label` | `auto` | 来源标记；`auto` 按降级状态自动选择 |
| `--skip-import` | 关闭 | 只写快照，不写库 |
| `--dry-run` | 关闭 | 只请求并打印，不写快照/数据库 |

可选环境变量 `GITHUB_TOKEN`：只用于提高 GitHub 限额，仍然只访问公开数据；
缺失时按未认证模式工作。令牌不会写入日志或快照。

## GitHub 限流行为

- 认证方式：默认未认证，GitHub Search API 约 **10 次/分钟**；脚本默认最多 3 页，
  正常只需 1–3 次请求。
- 响应头：读取 `X-RateLimit-Remaining`、`X-RateLimit-Reset`、`Retry-After`。
- 命中 403/429：
  - 等待时间 ≤ `--max-wait`：睡眠到限额重置后重试一次；
  - 等待时间 > `--max-wait`：放弃在线刷新；
  - 若本地有过期缓存，直接回退缓存（快照标记 `github_cache`）。
- 网络失败：按 1s / 2s / 4s 指数退避，最多 `--retries` 次；仍失败则回退过期缓存。
  没有缓存时返回码 2，不写快照、不写数据库。
- 部分页失败：前几页成功时保留已抓取部分，快照标记 `github_partial`；
  完全失败且无缓存时提示改用离线导入脚本。
- 空结果：GitHub 返回 0 条时不覆盖已有快照/数据，返回码 1。

降级矩阵：

| 情况 | 行为 | 数据标记 |
|---|---|---|
| 在线成功、分页完整 | 写缓存 + 快照 + 入库 | `github` |
| 在线成功、后续页失败 | 用已抓取部分入库 | `github_partial` |
| 在线失败、有过期缓存 | 用缓存入库 | `github_cache` |
| 在线失败、无缓存 | 不写库，返回码 2 | — |
| 离线导入固定快照 | 只读本地 JSON，不访问网络 | `github_snapshot` |

## 缓存与快照

- 缓存：`cache/search_<hash>.json`，键包含查询条件、每页条数与页码；TTL 内直接复用。
  缓存文件是运行时产物，不应提交到仓库。
- 快照：`snapshots/latest.json`，结构为
  `{source, fetched_at, window_days, since, query, collection, items[]}`。
- 固定快照 `stub_repos.json` 与真实刷新快照结构一致，可直接用于离线导入。

## 采集字段

| 字段 | 来源 | 说明 |
|---|---|---|
| `repo_id` | GitHub `id` | 唯一键 |
| `full_name` / `name` / `owner` | GitHub | 仓库名与所属账号 |
| `primary_language` | GitHub `language` | 可能为空，接口返回 `null` |
| `stars` | GitHub `stargazers_count` | 快照时刻值 |
| `topics` | GitHub `topics` | 公开标签，可能为空数组 |
| `description` | GitHub `description` | 可能为空，接口返回 `null` |
| `repo_created_at` | GitHub `created_at` | 用于「近 30 天新增仓库数」 |
| `pushed_at` | GitHub `pushed_at` | 最近推送时间，用于活跃窗口校验 |
| `collected_at` | 采集时间 | 接口 `refreshed_at` 取最大值 |
| `source` | 管线 | 见上方降级矩阵 |

不保存 `html_url`，不保存 owner 联系方式和贡献者列表。

## 已知限制

- star 数与 topics 是快照时刻状态，不是实时值；接口用 `refreshed_at` 标注。
- 「近 30 天新增仓库数」统计的是 GitHub 仓库创建时间，不代表新发现/新导入数量。
- 未认证 Search API 限额低；数据量大时请配置 `GITHUB_TOKEN` 或降低 `--limit`。
- 固定快照仅 30 条，适合演示与回归；生产展示应定期运行真实刷新脚本。
