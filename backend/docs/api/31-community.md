# 31 · 交流社区与隐式内容审核

> 状态：**已实现（2026-11-06；帖子点赞 2026-11-08、评论点赞 2026-11-09 补齐）** · 代码：`app/routers/community.py`、`app/services/community.py`、`app/services/moderation.py`
> 适用范围：用户端 `/api/v1/community/**`

## 1 与通用约定的已知例外

社区接口为兼容前端现有页面，保留以下例外；其余请求仍遵循 `00-conventions.md`：

| 项 | 通用约定 | 社区实际 |
|---|---|---|
| 响应字段命名 | `snake_case` | **`camelCase`**（`createdAt`、`repliesCount`、`avatarText`、`pageSize`） |
| 分页字段 | `items / page_size / has_next` | **`list / page / pageSize / total`** |
| 时间展示 | RFC 3339 | **`YYYY-MM-DD HH:mm`（CST）**，如 `2026-11-06 17:30` |
| 分页参数 | `page_size` | **`pageSize`** |

## 2 帖子列表

`GET /api/v1/community/posts`

鉴权：可选 Bearer。

- 未登录：仅返回 `PUBLISHED` 帖子；
- 已登录：返回 `PUBLISHED` 帖子 + **本人**的 `PENDING` / `REMOVED` 帖子
  （列表项带 `status` 与 `review`，刷新后待审徽标、驳回原因都不丢失）；
- 他人的 `PENDING` / `REMOVED` 帖子一律不返回，`total` 同样不计数；
- `review` 为最近一次人工处置 `{action, reason, reviewed_at}`，未处置时为 `null`。

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `page` | int | 1 | ≥ 1 |
| `pageSize` | int | 5 | 1–50 |

响应：

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "list": [
      {
        "id": "…",
        "title": "秋招复盘",
        "author": { "name": "陈思远", "school": "上海财经大学", "avatarText": "陈" },
        "tags": ["面经"],
        "createdAt": "2026-11-06 17:30",
        "repliesCount": 2,
        "likes": 0,
        "summary": "记录后端面试中的项目问题与复习计划。",
        "status": "PUBLISHED"
      }
    ],
    "page": 1,
    "pageSize": 5,
    "total": 1
  },
  "request_id": "…",
  "server_time": "2026-11-06T17:30:00+08:00"
}
```

帖子字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 帖子 ID |
| `title` | string | 标题 |
| `author` | object | `name` 取昵称；`school` 取注册邀请码决定的 `users.school_code` 映射校名（`school_code` 为空时回退历史画像学校），未识别为空串；`avatarText` 取昵称首字 |
| `tags` | string[] | 最多 5 个 |
| `createdAt` | string | CST 展示时间 |
| `repliesCount` | int | 已发布评论数；本人待审 / 已处置评论不计入 |
| `likes` | int | 该帖累计点赞数（冗余在 `community_posts.like_count`） |
| `likedByMe` | boolean | 当前 Bearer 用户是否已点赞；未登录恒为 `false` |
| `summary` | string | 正文压缩空白后截断 80 字 |
| `status` | string | `PUBLISHED` / `PENDING` / `REMOVED`；本人 `PENDING` / `REMOVED` 可见，其余待审内容不可见 |
| `review` | object \| null | 最近一次人工处置 `{action, reason, reviewed_at}` |

## 3 帖子详情

`GET /api/v1/community/posts/{post_id}`

鉴权：可选 Bearer。未登录仅返回 `PUBLISHED` 帖子；登录用户额外可读**本人**的
`PENDING` / `REMOVED` 帖子（带 `review`），用于查看审核状态与驳回理由。
不存在或对当前用户不可见统一返回 `404 / 80001`。

响应 `data` 直接是帖子对象（不是分页包装），在列表字段基础上增加：

| 字段 | 类型 | 说明 |
|---|---|---|
| `body` | string | 正文全文 |
| `replies` | array | 已发布评论 + 本人待审 / 已处置评论，按时间升序 |
| `replies[].id` | string | 评论 ID |
| `replies[].author` | object | 同帖子 `author` 结构 |
| `replies[].createdAt` | string | CST 展示时间 |
| `replies[].content` | string | 评论正文 |
| `replies[].status` | string | `PUBLISHED` / `PENDING` / `REMOVED` |
| `replies[].review` | object \| null | 本人评论最近一次人工处置结果 |
| `replies[].likes` | int | 该评论点赞数（实时聚合） |
| `replies[].likedByMe` | boolean | 当前 Bearer 用户是否已点赞该评论；未登录恒为 `false` |

## 4 发帖

`POST /api/v1/community/posts`（`201`）

鉴权：必须 Bearer。

请求：

```json
{
  "title": "秋招复盘",
  "body": "记录后端面试中的项目问题与复习计划。",
  "tags": ["面经"]
}
```

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `title` | string | 是 | 2–120 字符 |
| `body` | string | 是 | 2–2000 字符；兼容前端旧字段名 `content` |
| `tags` | string[] | 否 | ≤ 5 个，单个 ≤ 16 字符，自动去重 |

写入前执行隐式审核，响应包含 `moderation`：

```json
{
  "code": 0,
  "message": "created",
  "data": {
    "post": { "...": "同帖子详情，status 可能为 PENDING" },
    "moderation": {
      "decision": "allow",
      "reason_code": "OK",
      "reason": "符合社区规范",
      "source": "rule",
      "model": null,
      "latency_ms": 0,
      "error_kind": null,
      "audit_content_id": "…"
    }
  }
}
```

## 5 发表评论

`POST /api/v1/community/posts/{post_id}/comments`（`201`）

鉴权：必须 Bearer。

请求：

```json
{ "body": "感谢分享，SQL 部分很有帮助。" }
```

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `body` | string | 是 | 2–1000 字符；兼容旧字段名 `content` |

前置状态：

- 帖子不存在 → `404 / 80001`；
- 帖子非 `PUBLISHED` → `403 / 80006`（当前不可评论）。

响应：

```json
{
  "code": 0,
  "message": "created",
  "data": {
    "comment": {
      "id": "…",
      "postId": "…",
      "author": { "name": "陈思远", "school": "上海财经大学", "avatarText": "陈" },
      "createdAt": "2026-11-06 17:30",
      "content": "感谢分享，SQL 部分很有帮助。",
      "status": "PUBLISHED",
      "likes": 0,
      "likedByMe": false
    },
    "moderation": { "...": "同发帖" }
  }
}
```

只有 `PUBLISHED` 评论会累加 `repliesCount` 并对所有读者展示；
评论作者本人额外能在详情 `replies` 中看到自己 `PENDING` / `REMOVED` 的评论及 `review`。
新评论的点赞字段固定为 `likes=0`、`likedByMe=false`，与详情返回结构一致。

## 6 点赞 / 取消点赞

### 6.1 帖子点赞

`PUT /api/v1/community/posts/{post_id}/like`（点赞）、`DELETE /api/v1/community/posts/{post_id}/like`（取消）

鉴权：必须 Bearer。两个接口都是**幂等**的：重复点赞不会重复计数，重复取消不会把计数减成负数；
并发重复点赞由 `(post_id, user_id)` 唯一约束兜底，只有真正插入成功的那次才 `like_count + 1`。

前置状态：

- 帖子不存在 / 对当前用户不可见 → `404 / 80001`；
- 帖子非 `PUBLISHED` → `403 / 80006`（待审 / 已下架的帖子不可点赞）。

响应：

```json
{
  "code": 0,
  "message": "ok",
  "data": { "postId": "…", "liked": true, "likes": 12 }
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `postId` | string | 帖子 ID |
| `liked` | boolean | 当前用户是否已点赞（以数据库为准） |
| `likes` | int | 该帖当前点赞总数 |

实现口径：

- 关系表 `community_post_likes`（迁移 `0024`），`(post_id, user_id)` 唯一，删除帖子/用户级联清理；
- 点赞总数冗余在 `community_posts.like_count`，写入方在事务内 `+1 / -1`，取消时用删除影响行数防止重复扣减；
- 列表与详情按当前 Bearer 返回 `likedByMe`，一次 `IN` 查询覆盖整页，不做逐条查询；
- 点赞不触发内容审核（它不产生可展示文本，不进入审核链路）。

### 6.2 评论点赞

`PUT /api/v1/community/comments/{comment_id}/like`（点赞）、`DELETE /api/v1/community/comments/{comment_id}/like`（取消）

鉴权：必须 Bearer，幂等规则与帖子点赞相同（重复点赞不重复计数，重复取消不会产生负数）。

前置状态：

- 评论不存在 / 已删除 → `404 / 80002`；
- 评论或所属帖子非 `PUBLISHED` → `403 / 80006`（待审 / 已下架内容不可点赞）。

响应：

```json
{
  "code": 0,
  "message": "ok",
  "data": { "commentId": "…", "liked": true, "likes": 3 }
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `commentId` | string | 评论 ID |
| `liked` | boolean | 当前用户是否已点赞（以数据库为准） |
| `likes` | int | 该评论当前点赞总数 |

实现口径：

- 关系表 `community_comment_likes`（迁移 `0025`），`(comment_id, user_id)` 唯一，删除评论 / 用户级联清理；
- 评论点赞数**不冗余存储**：详情接口按本次返回的评论 ID 一次 `GROUP BY` 聚合，
  避免给 `community_comments` 增加计数列与双写同步逻辑；
- 详情 `replies[]` 同时返回 `likes` 与 `likedByMe`，未登录时 `likedByMe` 恒为 `false`；
- 点赞不触发内容审核。

## 7 隐式审核

### 7.1 三类结论

| decision | 业务处理 | HTTP |
|---|---|---|
| `allow` | 直接发布，`status=PUBLISHED` | `201` |
| `flag` | 写入但置为待审核，`status=PENDING`，仅作者本人列表/详情可见；等待管理员人工复核 | `201` |
| `block` | 拒绝写入，返回 `422 / 80003`；内容不落库 | `422` |

### 7.2 审核链路

1. **平台不提供审核算力，模型层不参与放行决策**：默认只跑本地规则；
2. **规则审核先行**（始终执行）：关键词、长度、链接数量、手机号 / 邮箱 / 身份证 / 疑似学号；
3. **BYOK 模型审核**（仅在用户已配置可用模型时）：返回 `allow / flag / block` 与原因码，仅作辅助判断；
4. **降级**：模型未配置、超时、上游失败、输出格式不合法时，一律采用规则结论，**不会阻断正常发帖**；
5. **隐私硬底线**：即使模型放行，规则命中手机号 / 邮箱 / 身份证 / 疑似学号时，至少升级为 `flag`（`source=hybrid`）。

### 7.3 常见原因码

| reason_code | 来源 | 含义 |
|---|---|---|
| `OK` | 规则 / 模型 | 通过 |
| `RULE_EMPTY` | 规则 | 内容为空或过短 |
| `RULE_PII` | 规则 | 包含手机号、邮箱、身份证或疑似学号 |
| `RULE_LINK` | 规则 | 外链数量超过 2 个 |
| `FRAUD` | 规则 | 疑似诈骗 / 刷单 / 代写代考 |
| `ABUSE` | 规则 | 辱骂或人身威胁 |
| `SEXUAL` | 规则 | 色情或低俗交易 |
| `ILLEGAL` | 规则 | 疑似违法交易 |
| `AD` | 规则 | 疑似广告或引流（加微信、扫码、付费内推等） |
| 模型返回码 | 模型 | 由模型给出并转大写，最多 32 字符 |

### 7.4 `moderation` 字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `decision` | string | `allow` / `flag` / `block` |
| `reason_code` | string | 原因码，见上表 |
| `reason` | string | 可读原因，最多 200 字 |
| `source` | string | `llm`（模型）/ `rule`（规则）/ `hybrid`（模型放行但规则隐私升级） |
| `model` | string \| null | 模型标识，规则审核为 `null` |
| `latency_ms` | int | 模型耗时，规则为 `0` |
| `error_kind` | string \| null | 模型降级原因，如 `output_validation_failed` / `llm_timeout` / `llm_error` |
| `audit_content_id` | string | 审核留痕对应的内容 ID；`block` 时也可用它申诉 |

## 8 审核留痕

每次审核写入 `moderation_records`（与业务内容同库）：

| 字段 | 说明 |
|---|---|
| `content_type` | `POST` / `COMMENT` |
| `content_id` | 写入前预分配的 ID；`block` 时对应一个未落库的内容 |
| `user_id` | 提交用户 |
| `decision` | `allow` / `flag` / `block` |
| `reason_code` / `reason_text` | 原因码与可读原因 |
| `source` / `model` / `latency_ms` / `error_kind` | 审核来源与降级信息 |
| `content_hash` / `excerpt` | 正文 SHA-256 与脱敏摘要（手机号、邮箱、身份证、学号已打码） |
| `created_at` | UTC 存储，接口展示时转 CST |

留痕在业务写入前独立提交，因此 `block` 的内容即使没有落库，也有可追溯记录，便于申诉与统计。

## 9 错误码

| HTTP | code | 场景 |
|---|---|---|
| `422` | `10001` | 字段校验失败（标题/正文长度、标签数量、未知字段） |
| `401` | `20001` | 未登录发帖 / 评论 / 点赞 |
| `403` | `20006` | 账号被禁用 |
| `404` | `80001` | 帖子不存在或已删除 |
| `404` | `80002` | 评论不存在或已删除（点赞评论时） |
| `422` | `80003` | 内容审核未通过（`decision=block`） |
| `403` | `80006` | 帖子 / 评论非 `PUBLISHED`，当前不可评论 / 点赞 |

## 10 当前未实现（边界）

以下接口在 `01-user-api.md` 中仍是草案，本模块**未实现**：

- 编辑 / 删除帖子、删除评论；
- 举报帖子。

管理端人工复核入口**已实现**，见
[02-admin-api.md 第 7 章](./02-admin-api.md#7-平台内容审核adminmoderation)：
`GET/PATCH /api/v1/admin/moderation/posts|comments` 管理待审队列与处置，
`GET /api/v1/admin/moderation/records|actions` 查询原始审核记录与人工处置留痕；
`SCHOOL_ADMIN` 仅限本校，`SUPER_ADMIN` 全部。
