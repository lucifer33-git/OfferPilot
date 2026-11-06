# 30 · 技术前沿动态（看板只读接口）

> 实施日期：2026-11-06 · 状态：**已实现**
> 数据源：GitHub 公开 Search API（未认证可调用）· 应用侧只读

## 1. 定位与合规

技术前沿模块用于回答「最近 30 天哪些开源技术方向活跃、语言/topic 分布如何」，
服务于学习规划与技能趋势，不服务于投递。因此：

- 只采集仓库级公开元数据：仓库名、主语言、star 数、最近推送时间、topics、简介；
- 不采集 owner 联系方式、贡献者、Issue/PR 作者等个人信息；
- 不调用需要登录的 GitHub 接口，不抓取网页 HTML，不采集明确禁止自动化的来源；
- 条目响应**不返回仓库 URL**，也不提供任何「去投递/去申请」入口；
- 数据口径必须可追溯：`refreshed_at`、`sample_size`、`source`、`source_note` 全部由接口返回。

## 2. 接口

### `GET /api/v1/dashboard/tech-frontier`

访客可读；可选 Bearer（登录态不影响返回结构）。

| 参数 | 类型 | 默认 | 约束 | 说明 |
|---|---|---|---|---|
| `page` | int | 1 | ≥ 1 | 代表条目页码 |
| `page_size` | int | 6 | 1–50 | 每页代表条目数 |
| `top_n` | int | 10 | 1–30 | 语言 / topic 聚合返回的 Top N |

响应仍使用统一信封 `{code, message, data, request_id, server_time}`；HTTP 2xx 时 `code=0`。

### 2.1 `data` 字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `refreshed_at` | string \| null | 最新快照采集时间（RFC 3339，+08:00）；无数据时 `null` |
| `window_days` | int | 活跃/新增统计窗口，固定 `30` |
| `new_repos_since` | string \| null | 新增仓库统计起点（UTC 日期，`refreshed_at - 30d`）；无数据时 `null` |
| `source` | string | 数据来源标记；无数据为 `none` |
| `source_note` | string | 可直接展示的来源说明；含降级/快照/桩数据时会显式提示 |
| `sample_size` | int | 当前快照仓库总数，也是聚合占比分母 |
| `top_n` | int | 本次聚合 Top N |
| `aggregates.languages` | array | `[{name, repo_count, ratio}]`；语言缺失归为 `未标注` |
| `aggregates.topics` | array | `[{name, repo_count, ratio}]`；一仓多 topic，占比之和可能 > 100% |
| `aggregates.new_repos_30d` | int | GitHub 仓库创建时间落在窗口内的数量 |
| `items` | array | 代表条目，按 star 降序、仓库名升序 |
| `items[].repo_name` | string | 仓库全名（`owner/name`） |
| `items[].language` | string \| null | 主语言；GitHub 无法识别时为 `null` |
| `items[].stars` | int | 快照时的 star 数 |
| `items[].description` | string \| null | 仓库简介；上游为空时为 `null`，不填占位文案 |
| `page` / `page_size` | int | 当前分页 |
| `total` | int | 条目总数，等于 `sample_size` |
| `has_next` | bool | 是否还有下一页 |

> 条目严格只含 `repo_name` / `language` / `stars` / `description` 四项。
> 不返回 `topics`、`pushed_at`、`html_url`，避免把看板变成外链导航。

### 2.2 `source` 取值与展示口径

| `source` | 含义 | `source_note` 提示 |
|---|---|---|
| `github` | 在线刷新成功且分页完整 | GitHub 公开仓库数据（未认证 Search API 采集） |
| `github_partial` | 前几页成功、后续页失败，保留已抓取部分 | 包含部分分页数据 |
| `github_cache` | 在线刷新失败，回退本地过期缓存 | 包含本地缓存数据（降级结果） |
| `github_snapshot` | 离线导入的固定快照（仓库内 `stub_repos.json`） | 固定快照（非实时），刷新时间见 `refreshed_at` |
| `stub` | 测试/演示桩数据 | 离线桩数据，不代表实时 GitHub 数据 |
| `none` | 尚未导入任何数据 | 数据尚未导入 |

多个来源混存时，`source` 用逗号拼接（如 `github_snapshot,github`），`source_note` 同时列出对应提示。

### 2.3 空态

数据库无数据时返回 200，不报错、不编造：

```json
{
  "refreshed_at": null,
  "window_days": 30,
  "new_repos_since": null,
  "source": "none",
  "source_note": "技术前沿数据尚未导入；可运行 scripts/import_tech_frontier.py 导入固定快照",
  "sample_size": 0,
  "top_n": 10,
  "aggregates": {"languages": [], "topics": [], "new_repos_30d": 0},
  "items": [],
  "page": 1,
  "page_size": 6,
  "total": 0,
  "has_next": false
}
```

### 2.4 聚合口径

- **语言分布**：按每条仓库的 `primary_language` 计数；空值显式归为 `未标注`，不推断语言。
- **topic 分布**：每个仓库的 `topics` 数组逐项计数；一个仓库有多个 topic 时会重复计入，
  因此 `repo_count` 之和可能大于 `sample_size`，占比之和可能超过 100%。
- **近 30 天新增仓库数**：以最新快照时间 `refreshed_at` 为基准向前 30 天，
  统计 GitHub `created_at` 落在窗口内的仓库数；不按导入时间、不按 star 估算。
- **占比**：`repo_count / sample_size`，保留 4 位小数；`sample_size=0` 时为空态。

### 2.5 参数错误

| 场景 | HTTP | 业务码 |
|---|---|---|
| `page < 1`、`page_size < 1` 或 `> 50`、`top_n > 30` | 422 | `10001` |
| 未知查询参数 | 422 | `10001` |

### 2.6 示例

```bash
curl "http://127.0.0.1:8000/api/v1/dashboard/tech-frontier?page=1&page_size=3&top_n=5"
```

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "refreshed_at": "2026-11-06T13:51:00+08:00",
    "window_days": 30,
    "new_repos_since": "2026-10-07",
    "source": "github_snapshot",
    "source_note": "包含 GitHub 公开仓库固定快照（非实时），刷新时间见 refreshed_at",
    "sample_size": 30,
    "top_n": 5,
    "aggregates": {
      "languages": [
        {"name": "Python", "repo_count": 9, "ratio": 0.3},
        {"name": "TypeScript", "repo_count": 9, "ratio": 0.3}
      ],
      "topics": [
        {"name": "ai", "repo_count": 7, "ratio": 0.2333}
      ],
      "new_repos_30d": 0
    },
    "items": [
      {
        "repo_name": "public-apis/public-apis",
        "language": "Python",
        "stars": 496476,
        "description": "A collective list of free APIs"
      }
    ],
    "page": 1,
    "page_size": 3,
    "total": 30,
    "has_next": true
  }
}
```

## 3. 实现位置

| 层 | 文件 |
|---|---|
| 路由 | `app/routers/tech_frontier.py` |
| 聚合服务 | `app/services/tech_frontier.py` |
| 模型 | `app/models/tech_frontier.py` |
| 迁移 | `alembic/versions/0014_tech_frontier_repos.py` |
| 离线导入 | `scripts/import_tech_frontier.py` |
| 真实刷新 | `scripts/refresh_tech_frontier.py` |
| 运维说明 | `data/tech_frontier/README.md` |
| 测试 | `tests/test_tech_frontier_api.py`、`test_tech_frontier_import.py`、`test_tech_frontier_github.py` |

## 4. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v0.3.5 | 2026-11-06 | 新增技术前沿动态数据管线与 `GET /dashboard/tech-frontier` 只读接口 |
