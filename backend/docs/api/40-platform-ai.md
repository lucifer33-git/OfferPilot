# 平台级 AI 算力（超管控制台）

> 状态：**已实现（2026-11-11）** · 代码：`app/services/platform_ai.py`、`app/routers/platform_ai_admin.py`
> 迁移：`0026_platform_ai`（新增 3 张表，不改动 `user_ai_configs`）
> 相关：BYOK 个人配置见 `33-ai-config.md`；助手调用链见 `38-assistant.md`

## 1. 背景与定位

学校提供统一的 AI 网关（配额按周计）。由超级管理员在后台录入平台 key 与模型，平台统一出算力；用户仍可自带 key（BYOK）。

**调用优先级（服务端唯一口径）**

1. 用户自带且状态为 `ACTIVE` 的可用 key；
2. 平台 key（`status=ACTIVE` 且已配置密钥）；
3. 两者都不可用 → 沿用既有 `100006`（未配置模型），助手返回 `409/100006`，报告/学习规划降级为规则模板。

`status=DISABLED` 的平台配置视同未配置。

## 2. 存储与加密

| 表 | 说明 |
|---|---|
| `platform_ai_configs` | 单行全局配置（`scope` 唯一约束 = `GLOBAL`）；`api_key_cipher` 只存 Fernet 密文，`key_hint` 只存后四位；`updated_by` / `updated_by_student_id` 记录最近一次变更人（学号脱敏） |
| `platform_ai_usage` | 按 `(user_id, usage_date)` 唯一聚合，`usage_date` 为 **UTC** 自然日（与既有 `user_ai_configs.daily_date` 口径一致） |
| `platform_ai_config_audits` | 变更审计：操作人 id、脱敏学号、动作、**改动字段名**、来源 IP、时间 |

约束：

- 密钥使用现有 `AI_CONFIG_ENCRYPTION_KEY`（Fernet）加密；未配置该环境变量时读写接口返回 `503/60006`，不静默降级。
- 任何接口、日志、审计都**不出现**明文密钥或密文；GET 只回 `key_hint`（后四位）。
- 审计只记录字段名，例如 `["base_url","model_name","api_key"]`，绝不记录值。

## 3. 权限

四个接口均要求 `users.role = SUPER_ADMIN`（`require_super_admin`）：

- `SCHOOL_ADMIN`、`USER`、未登录分别返回 `403/20008`、`403/20008`、`401/20001`。
- 权限校验在后端兜底，不依赖前端隐藏入口。

## 4. 接口

### 4.1 读取平台配置

```
GET /api/v1/admin/ai/platform
Authorization: Bearer <access_token>
```

成功 `200`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `available` | bool | 服务端是否配置了加密密钥（`60006` 的预检位） |
| `configured` | bool | 是否已有平台配置行 |
| `provider` | string \| null | `deepseek` / `dashscope` / `openai-compatible` / `ollama` |
| `base_url` | string \| null | 实际生效地址 |
| `model_name` | string \| null | 实际生效模型 |
| `key_hint` | string \| null | **仅后四位**；无密钥为 `null` |
| `has_key` | bool | 是否已存密钥 |
| `status` | `ACTIVE` \| `DISABLED` \| null | 平台算力开关 |
| `updated_at` | string \| null | ISO8601（带时区） |
| `updated_by_student_id` | string \| null | 最近变更人学号（脱敏，如 `20****34`） |

### 4.2 更新平台配置

```
PUT /api/v1/admin/ai/platform
Authorization: Bearer <access_token>
Content-Type: application/json
```

请求体（全部可选，**传了才覆盖**；同时兼容 camelCase）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `provider` | string | 切换服务商；未同时传 `base_url`/`model_name` 时重置为该服务商预设 |
| `base_url` | string | 自定义网关地址，需通过第 6 节主机白名单校验 |
| `model_name` | string | 模型标识 |
| `api_key` | string | 传非空才重新加密覆盖；传 `null`/空串表示保持不变。**切换 `provider` 或 `base_url` 且未传新 key 时返回 `422/60001`**，避免把旧厂商密钥发到新地址 |
| `status` | `ACTIVE` \| `DISABLED` | 开关；`ACTIVE` 且服务商需要密钥时，库里必须有密钥 |

成功 `200`：返回 4.1 的对象。

- 至少提供一个字段，否则 `422/10001`。
- 无实际变化时不写审计；有变化时追加一条审计。
- `api_key` 长度 ≤ 8 时不生成 `key_hint`（避免后四位等于明文），4.1 返回空串。

### 4.3 连通性测试

```
POST /api/v1/admin/ai/platform/test
Authorization: Bearer <access_token>
```

无请求体。用已存配置向 `/chat/completions` 发一次最小请求（`max_tokens=1`），只返回：

| 字段 | 类型 | 说明 |
|---|---|---|
| `ok` | bool | 上游是否 2xx |
| `provider` / `model_name` | string | 本次测试使用的配置 |
| `latency_ms` | int | 端到端耗时（毫秒） |
| `upstream_status` | int \| null | 上游 HTTP 状态码；超时/网络失败为 `null` |
| `error_kind` | string \| null | `timeout` / `network` / `blocked` / `unavailable` / `upstream_error` |

- 不回显密钥、上游响应体或解析细节。
- 未配置密钥时返回 `422/60001`；未配置加密密钥时 `503/60006`。

### 4.4 用量统计

```
GET /api/v1/admin/ai/platform/usage?top=10
Authorization: Bearer <access_token>
```

| 参数 | 说明 |
|---|---|
| `top` | 按**当日调用次数**取前 N 个用户，1–50，默认 10 |

成功 `200`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `global.call_count` | int | 平台 key 累计调用次数 |
| `global.token_count` | int | 平台 key 累计 token |
| `today.date` | string | 按 `Asia/Shanghai` 切日的日期 `YYYY-MM-DD` |
| `today.call_count` / `today.token_count` | int | 当日用量（预算熔断依据） |
| `limits.daily_call_limit` / `daily_token_limit` | int | 全局日预算，`0` = 不限 |
| `limits.user_daily_call_limit` / `user_daily_token_limit` | int | 沿用个人每日限额 |
| `top_users[]` | array | `{user_id, student_id, call_count, token_count}`；`student_id` 为脱敏值，无学号时为 `null` |

> 视图口径：`top_users` 为**平台级全局视图**，按平台 key 汇总所有学校用户，不按 `school_code` 拆分（超管本身是平台角色）。

## 5. 额度与熔断

- **个人限额沿用** `AI_DAILY_CALL_LIMIT` / `AI_DAILY_TOKEN_LIMIT`，超限 `429/60005`。平台调用同样按用户计数，避免「不配 key 就无限用」。
- **统一预占**：助手、报告、学习规划、内容审核在**请求上游之前**都走 `platform_ai.reserve_call`，用条件更新原子占用一次调用；助手随后只补记 token，其余入口在 `create_pipeline` 阶段完成预占。
- **全局日预算**：`PLATFORM_AI_DAILY_CALL_LIMIT` / `PLATFORM_AI_DAILY_TOKEN_LIMIT`（`0` = 不限，生产必须设非 0）。超限后所有走平台 key 的调用在发请求前快速失败：
  - 助手：`429/60009`，不消耗上游额度；
  - 报告 / 学习规划：直接降级为规则模板，`generated_by=template`，不请求上游。
- 计数时机：调用次数在请求前预占（计入 `platform_ai_usage` 表，跨进程/重启累计）；token 在真实调用成功后补记，不因统计失败回滚已生成内容。
- 并发：预占使用 `UPDATE ... WHERE call_count < limit` 的条件更新，多个并发请求不会同时越过上限。

## 6. 安全边界（base_url）

保存时（`PUT`）做最小校验：

- 仅允许 `http` / `https`；禁止带用户名/密码、非法端口；
- 主机必须在白名单内：**当前服务商预设域名** ∪ `PLATFORM_AI_ALLOWED_HOSTS` ∪ 内网放行名单；
  内网放行名单 = `AI_PRIVATE_HOSTS` + `ollama` 预设的回环地址（`127.0.0.1`/`localhost`/`::1`）；
- 平台 key 默认只允许 `https`；`http` 必须先把主机显式写入 `PLATFORM_AI_ALLOWED_HOSTS` 或内网放行名单；
- 未命中统一返回 `422/60008`。

真实探测/调用时复用与 BYOK 相同的 SSRF 防护：解析全部 A/AAAA、默认拒绝回环/私网/链路本地/保留地址、连接固定到已校验 IP、关闭重定向与环境代理。仅当主机在 `AI_PRIVATE_HOSTS`（或 `ollama` 预设回环）中时才放行内网；`169.254.169.254` 等云元数据地址**永远拒绝**。「保存成功」不等于「一定可连通」，需通过 4.3 验证。

## 7. 错误码

| code | HTTP | message | 触发场景 |
|---|---|---|---|
| `60001` | 422 | 未配置模型 / 平台尚未配置 AI 密钥 | 启用平台算力但库中无密钥；密钥无法解密；换服务商/地址但未补新 key |
| `60006` | 503 | 服务端缺少加密密钥 | 未设置 `AI_CONFIG_ENCRYPTION_KEY` |
| `60008` | 422 | 该地址不被允许 | `base_url` 不在白名单 / 协议不合法 |
| `60009` | 429 | 平台 AI 今日算力已用尽，请明日再试或配置个人密钥 | 全局日预算超限 |

其余错误码（`100006`、`60005`、`20008`）沿用既有定义。

## 8. 部署配置

```dotenv
# 自定义网关域名白名单（逗号分隔）；服务商预设域名默认放行
PLATFORM_AI_ALLOWED_HOSTS=
# 显式放行本机/内网 LLM 网关（逗号分隔主机名/IP，可带协议与端口）
# 留空时仅 ollama 预设的回环地址可用；云元数据地址永远拒绝
AI_PRIVATE_HOSTS=
# 全局每日预算：生产环境必须设置为非 0（0 = 不限，仅本地联调）
# 代码默认 3000 次 / 10,000,000 token，漏配时仍有兜底
PLATFORM_AI_DAILY_CALL_LIMIT=3000
PLATFORM_AI_DAILY_TOKEN_LIMIT=10000000
```

平台 key 由超管在控制台录入，**不需要**写进 `.env`；`.env` 只保留加密密钥与白名单/预算。

## 9. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v0.3.17 | 2026-11-11 | 二次审计修复：预占改为独立短事务立即提交（不跨 LLM 调用持 SQLite 写锁）、补 `usage_limit_exceeded → 60005` 映射、`AI_PRIVATE_HOSTS` 显式放行本机/内网网关（ollama 预设自动放行回环） |
| v0.3.16 | 2026-11-11 | 安全审计修复：预算统一原子预占、跨请求累计到 `platform_ai_usage`、默认预算非 0、换商必须补 key、短 key 不回显、按 `Asia/Shanghai` 切日；注明用量为平台级全局视图 |
| v0.3.15 | 2026-11-11 | 首次成文：平台 AI 配置读写/测试/用量、调用优先级、全局预算熔断、主机白名单与审计；迁移 `0026_platform_ai`；错误码补 `60009` |
