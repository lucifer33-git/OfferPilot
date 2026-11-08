# 用户反馈（v0.7，2026-11-08）

> 登录用户与游客都可提交；游客限额更严格。
> 后台读取按学校隔离：`SCHOOL_ADMIN` 仅本校提交者，`SUPER_ADMIN` 全部。
> 垃圾内容判定与团队招募共用 `app/utils/spam.py`，不重复实现。

## 1 提交反馈

```
POST /api/v1/feedback
```

- **鉴权**：无（`Authorization` 可选）。携带 `Authorization` 时按登录用户校验，坏令牌仍返回 `401`。
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `type` | string | 是 | `FEATURE_SUGGESTION`（功能建议）/ `PROBLEM_REPORT`（问题反馈）/ `CONTENT_CORRECTION`（内容纠错）/ `OTHER`（其他） |
| `content` | string | 是 | 5–2000 字（上限 `FEEDBACK_CONTENT_MAX_LENGTH`） |
| `contact` | string | 否 | ≤120，手机/邮箱/微信等，用于回访 |
| `page_path` | string | 否 | ≤256，出问题的页面路径，如 `/dashboard` |

- **成功 `200`**

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "id": "0193...",
    "user_id": "0193...",
    "school_code": "SUFE",
    "type": "PROBLEM_REPORT",
    "type_label": "问题反馈",
    "content": "……",
    "contact": "13800001234",
    "page_path": "/dashboard",
    "status": "NEW",
    "status_label": "待处理",
    "handled_by": null,
    "handled_at": null,
    "created_at": "2026-11-08T10:00:00+08:00",
    "updated_at": "2026-11-08T10:00:00+08:00"
  },
  "request_id": "...",
  "server_time": "..."
}
```

游客提交时 `user_id` 与 `school_code` 为 `null`；登录用户提交时 `school_code` 从账号冗余落库。

- **防刷**

| 场景 | 窗口 | 配置项 |
|---|---|---|
| 登录用户按 IP | 1 小时 | `FEEDBACK_IP_LIMIT_PER_HOUR`（默认 20） |
| 登录用户按账号 | 1 小时 | `FEEDBACK_USER_LIMIT_PER_HOUR`（默认 10） |
| 游客按 IP | 1 小时 | `FEEDBACK_GUEST_IP_LIMIT_PER_HOUR`（默认 3） |

- **去重**：同一 `contact` 在 `FEEDBACK_DUPLICATE_WINDOW_HOURS`（默认 24 小时）内重复提交 → `409 / 11002`。
- **垃圾内容**：链接过多、营销关键词、长文本字符种类过少或重复行 → `422 / 11001`。

- **错误**

| HTTP | code | 场景 |
|---|---|---|
| 401 | 20001 / 20002 / 20003 | 携带了无效/过期令牌 |
| 422 | 10001 | 类型非法、内容长度不合法 |
| 422 | 11001 | 疑似垃圾内容 |
| 409 | 11002 | 同联系方式重复提交 |
| 429 | 10004 | 超过 IP / 用户 / 游客窗口限额 |

## 2 我的反馈列表（登录用户）

```
GET /api/v1/feedback/mine?status=NEW&page=1&page_size=20
```

- **鉴权**：Bearer；未登录 `401 / 20001`。
- **数据范围**：只返回 `user_id == 当前登录用户` 的记录，服务端不接受 `user_id` / `school_code` 参数，
  无法借参数查看他人或其它学校数据；游客提交的记录（`user_id=null`）不会出现在任何人的列表中。
- **查询参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `status` | string | 否 | `NEW` / `PROCESSING` / `RESOLVED` / `CLOSED` |
| `page` | int | 否 | 默认 1，最小 1 |
| `page_size` | int | 否 | 默认 20，范围 1–50；越界返回 `422` |

- **成功 `200`**：`items`（结构同提交响应，仅本人数据）+ `page` / `page_size` / `total` / `has_next`，
  按创建时间倒序；`has_next = page * page_size < total`。
- **空结果**：`items=[]`、`total=0`、`has_next=false`，不返回 `404`。

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "items": [
      {
        "id": "0193...",
        "user_id": "0193...",
        "school_code": "SUFE",
        "type": "PROBLEM_REPORT",
        "type_label": "问题反馈",
        "content": "……",
        "contact": "13800001234",
        "page_path": "/dashboard",
        "status": "NEW",
        "status_label": "待处理",
        "handled_by": null,
        "handled_at": null,
        "created_at": "2026-11-08T10:00:00+08:00",
        "updated_at": "2026-11-08T10:00:00+08:00"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 1,
    "has_next": false
  },
  "request_id": "...",
  "server_time": "..."
}
```

## 3 反馈列表（管理端）

```
GET /api/v1/admin/feedback?status=NEW&school_code=SUFE&page=1&page_size=20
```

- **鉴权**：Bearer；`SCHOOL_ADMIN` 与 `SUPER_ADMIN` 均可（`USER` → `403 / 20008`）
- **学校隔离**
  - `SCHOOL_ADMIN`：强制只看 `school_code == 本人学校`；游客反馈（`school_code=null`）不可见。
  - `SUPER_ADMIN`：默认全部；`school_code` 参数可按学校筛选。
  - `SCHOOL_ADMIN` 的 `school_code` 参数被忽略。
- **查询参数**：`status`（`NEW` / `PROCESSING` / `RESOLVED` / `CLOSED`）、`page`、`page_size`（上限 50）
- **成功 `200`**：`items`（结构同提交响应）+ `page` / `page_size` / `total` / `has_next`，按创建时间倒序。
- **学校字段**：接口只返回 `school_code`，**不返回 `school_name`**；学校名称由前端用本地映射展示，
  新增学校只需前后端同步配置，不依赖后端字典。

## 4 状态流转

```
PATCH /api/v1/admin/feedback/{feedback_id}
```

- **鉴权**：Bearer；`SCHOOL_ADMIN` / `SUPER_ADMIN`
- **请求体**：`{"status": "PROCESSING" | "RESOLVED" | "CLOSED" | "NEW"}`
- **成功 `200`**：更新后的反馈对象；`handled_by` 为当前操作人，`handled_at` 为处理时间。
- **越权**：`SCHOOL_ADMIN` 处理其它学校反馈按「不存在」返回 `404 / 10002`，避免 ID 枚举。
- 状态可回退（如 `RESOLVED → PROCESSING`），每次都记录最新处理人和时间。

## 5 配置

| 环境变量 | 默认 | 含义 |
|---|---|---|
| `FEEDBACK_IP_LIMIT_PER_HOUR` | 20 | 登录用户按 IP 每小时上限 |
| `FEEDBACK_USER_LIMIT_PER_HOUR` | 10 | 登录用户按账号每小时上限 |
| `FEEDBACK_GUEST_IP_LIMIT_PER_HOUR` | 3 | 游客按 IP 每小时上限（更严） |
| `FEEDBACK_DUPLICATE_WINDOW_HOURS` | 24 | 同联系方式去重窗口 |
| `FEEDBACK_CONTENT_MAX_LENGTH` | 2000 | 内容长度上限 |

## 6 数据表

`user_feedback`（迁移 `0020`）：`id`、`user_id`、`school_code`、`type`、`content`、`contact`、`page_path`、`status`、`handled_by`、`handled_at`、`created_at`、`updated_at`。
索引覆盖状态/学校/联系方式/提交人 + 创建时间，满足后台筛选与去重查询。
