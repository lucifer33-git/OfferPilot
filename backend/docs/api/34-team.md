# 团队招募申请（34-team）

> 产出：backend · 日期：2026-11-06 · 状态：已实现
> 关联迁移：`0017_team_applications` · 关联脚本：无

## 1. 定位

「加入我们」页面是**团队招募与合作**入口，不是公测报名。申请表用于收集候选成员信息，
公开只能提交，**没有任何公开查询接口**；读取与状态流转仅 `SCHOOL_ADMIN` / `SUPER_ADMIN`。

## 2. 数据表 `team_applications`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | uuid | 主键 |
| `name` | varchar(64) | 姓名 |
| `student_id_or_department` | varchar(120) | 学号或院系 |
| `roles` | JSON[] | 意向角色，1–6 个，去重 |
| `skills_experience` | text | 技能与经历，10–3000 字 |
| `weekly_hours` | varchar(32) | 每周可投入，如 `10-15 小时` |
| `contact` | varchar(120) | 联系方式（手机/邮箱/微信等） |
| `portfolio_url` | varchar(512) | 作品链接，可空；仅接受 http/https |
| `extra_notes` | text | 补充说明，≤2000 |
| `status` | varchar(16) | `PENDING` / `CONTACTED` / `REJECTED` |
| `handled_by` | uuid | 最后处理的管理员，可空 |
| `handled_at` | datetime | 最后处理时间，可空 |
| `created_at` / `updated_at` | datetime | 创建 / 更新时间 |

索引：`(status, created_at)`、`(contact, created_at)`（重复提交判断）。

## 3. 公开提交

### `POST /api/v1/team/applications`

无需登录。

请求：

```json
{
  "name": "张三",
  "student_id_or_department": "2023110456",
  "roles": ["前端开发", "内容运营"],
  "skills_experience": "两年 React 项目经验，负责组件库与首屏性能优化。",
  "weekly_hours": "10-15 小时",
  "contact": "zhangsan@example.com",
  "portfolio_url": "https://github.com/zhangsan",
  "extra_notes": "希望暑假期间参与团队项目。"
}
```

成功 `201`：

```json
{
  "id": "…",
  "status": "PENDING",
  "status_label": "待处理",
  "created_at": "…"
}
```

只回传 id/状态/时间，不回显申请正文。

### 3.1 防刷规则

- **限流**：同 IP 每小时 `TEAM_APPLICATION_IP_LIMIT_PER_HOUR`（默认 3）次；
  超限 `429 / 10004`，带 `Retry-After`。
- **重复提交**：同 `contact` 在 `TEAM_APPLICATION_DUPLICATE_WINDOW_HOURS`（默认 24）
  小时内再次提交 → `409 / 11002`。
- **明显垃圾内容** → `422 / 11001`：
  - 全字段 URL 数量 > 5；
  - 长文本字符重复度过低（如整段 `aaaa…`）；
  - 连续 4 行以上完全相同的文本；
  - 命中少量明确垃圾关键词（代写代发、刷单、博彩、贷款秒批、办证、高额返利）。
- **长度/字段校验**由 Pydantic 完成：缺失、超长、角色为空、作品链接非 http/https → `422 / 10001`。

## 4. 管理员接口

### `GET /api/v1/team/applications`

鉴权：`SCHOOL_ADMIN` / `SUPER_ADMIN`；非管理员 `403 / 20008`，未登录 `401 / 20001`。

| 参数 | 默认 | 说明 |
|---|---|---|
| `status` | 全部 | `PENDING` / `CONTACTED` / `REJECTED`；非法值 422 |
| `page` | 1 | ≥1 |
| `page_size` | 20 | 1–50 |

响应：

```json
{
  "items": [
    {
      "id": "…",
      "name": "张三",
      "student_id_or_department": "2023110456",
      "roles": ["前端开发"],
      "skills_experience": "…",
      "weekly_hours": "10-15 小时",
      "contact": "…",
      "portfolio_url": "…",
      "extra_notes": "…",
      "status": "PENDING",
      "status_label": "待处理",
      "handled_by": null,
      "handled_at": null,
      "created_at": "…",
      "updated_at": "…"
    }
  ],
  "page": 1,
  "page_size": 20,
  "total": 3,
  "has_next": false
}
```

按 `created_at DESC` 排序。

### `PATCH /api/v1/team/applications/{application_id}`

鉴权：`SCHOOL_ADMIN` / `SUPER_ADMIN`。

请求：`{"status": "CONTACTED"}`（`PENDING` / `CONTACTED` / `REJECTED`）。

- 改为 `CONTACTED` / `REJECTED` 时记录 `handled_by`、`handled_at`；
- 改回 `PENDING` 时清空处理人/时间；
- 申请不存在 → `404 / 11004`；非法状态 → `422 / 10001`。

## 5. 隐私边界

- 不提供公开列表、详情或按 id 查询；`GET` 一律要求 `SCHOOL_ADMIN` / `SUPER_ADMIN`。
- 公网响应不包含内部处理记录以外的信息；申请正文只在管理员接口返回。
- 日志与审计不记录申请正文，避免敏感信息落盘。
