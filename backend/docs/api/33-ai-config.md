# 33. AI 模型配置（BYOK）接口契约（v0.3.10）

> 适用范围：用户自带模型（BYOK）配置的读取、保存、清除与连通性测试。
> 实现位置：`app/routers/ai.py`、`app/services/ai_config.py`、`app/core/ssrf.py`。
> 本文与代码冲突时以代码为准，并同步更新本文。

## 1. 接口清单

| 方法 | 路径 | 鉴权 | 落库 | 说明 |
|---|---|---|---|---|
| `GET` | `/api/v1/ai/config` | Bearer | 否 | 读取当前用户配置，只回显密钥后四位 |
| `PUT` | `/api/v1/ai/config` | Bearer | **是** | 保存/更新配置；保存前先做真实连通性探测，失败不落库 |
| `DELETE` | `/api/v1/ai/config` | Bearer | **是** | 清除当前用户配置 |
| `POST` | `/api/v1/ai/config/test` | Bearer | 否 | 连通性测试，可使用一次性密钥 |
| `POST` | `/api/v1/ai/test` | Bearer | 否 | 与 `/ai/config/test` 等价的兼容路径 |

- 所有接口都要求登录，按 `user_id` 隔离；A 的配置不会被 B 读取或复用。
- 响应统一信封：`{code, message, data, request_id, server_time}`；成功时 HTTP 200 且 `code=0`。
- 请求体为 `application/json`，未声明字段会被拒绝（422/`10001`）。

## 2. 请求字段

字段同时接受前端的 camelCase 与后端的 snake_case：

| 字段 | 别名 | 类型 | 长度 | 说明 |
|---|---|---|---|---|
| `provider` | — | string | ≤32 | 服务商；接受 `DeepSeek` / `百炼` / `Ollama` / `OpenAI` 兼容等展示名，服务端归一化 |
| `base_url` | `baseUrl` | string \| null | ≤255 | 模型服务地址；缺省时使用服务商默认地址；**必须满足第 5 节安全限制** |
| `model_name` | `model` | string \| null | ≤128 | 模型名；缺省时使用服务商默认模型 |
| `api_key` | `apiKey` | string \| null | ≤512 | 密钥；空字符串表示沿用已保存的密钥 |

服务端归一化后的 `provider` 取值：`deepseek`、`dashscope`、`ollama`、`openai-compatible`。

默认值（`backend/ai/config.py` 的 `PROVIDER_PRESETS`）：

| provider | 默认 `base_url` | 默认 `model_name` | 是否必须密钥 |
|---|---|---|---|
| `deepseek` | `https://api.deepseek.com/v1` | `deepseek-chat` | 是 |
| `dashscope` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` | 是 |
| `ollama` | `http://127.0.0.1:11434/v1` | `qwen2.5:7b` | 否 |
| `openai-compatible` | 空（必须显式填写） | 空（必须显式填写） | 是 |

> **注意**：Ollama 的默认地址是本机回环地址，按第 5 节会被拒绝。自己的 Ollama 必须通过可公网访问的 **https 域名**（反向代理、内网穿透域名等）暴露后再填写；直接把 `127.0.0.1` / 内网 IP 填进 `base_url` 不会被放行。

## 3. 响应字段

`GET /ai/config`、`PUT /ai/config` 的 `data`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `available` | bool | 服务端是否配置了 `AI_CONFIG_ENCRYPTION_KEY`；为 `false` 时配置功能不可用 |
| `configured` | bool | 当前用户是否已保存配置 |
| `provider` | string \| null | 归一化后的服务商 |
| `base_url` / `baseUrl` | string \| null | 已保存的服务地址 |
| `model_name` / `model` | string \| null | 已保存的模型名 |
| `key_hint` / `apiKeyTail` | string \| null | 密钥后四位，**永不返回明文** |
| `status` | string \| null | `ACTIVE`；密文无法解密时为 `INVALID` |
| `message` | string \| null | `INVALID` 时的可读原因 |
| `usage` | object \| null | `call_count`、`token_count`、`daily_calls`、`daily_tokens`、`daily_call_limit`、`daily_token_limit` |
| `updated_at` / `updatedAt` | string \| null | ISO 8601，带时区偏移 |

`POST /ai/config/test`、`POST /ai/test` 的 `data`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `ok` | bool | 探测成功恒为 `true`；失败走错误码 |
| `provider` | string | 归一化后的服务商 |
| `model_name` / `model` | string | 实际探测的模型 |
| `base_url` / `baseUrl` | string | 实际探测的地址 |
| `latencyMs` | int | 探测耗时（毫秒） |
| `models` | string[] | 当前只回填本次探测的模型 |

`DELETE /ai/config` 的 `data`：`{"deleted": true}`。

## 4. 状态语义

- `available=false`：部署方未配置加密密钥，`PUT` 返回 503/`60006`；`GET` 仍可访问，返回 `configured=false`。
- `configured=false`：当前用户没有任何配置；`usage` 为 `null`。
- `status=INVALID`：数据库中的密文无法用当前密钥解密（通常是部署方更换了 `AI_CONFIG_ENCRYPTION_KEY`）。此时接口仍返回 200 并给出 `message`，不把解密失败静默当成可用；生成链路会降级到规则模板。
- 保存配置时先探测、后落库；探测失败不会覆盖已有配置。

## 5. `base_url` 安全限制（SSRF 防护）

`base_url` 是用户可控输入，后端会据此主动发起请求，因此按以下规则校验。**违反任何一条都返回统一错误，不返回解析细节。**

### 5.1 协议与地址写法

- 仅允许 `https`。
- `http` 仅在部署方通过 `AI_HTTP_ALLOWED_HOSTS` 显式加入域名白名单时允许（逗号分隔、按主机名精确匹配，不含端口与路径）。
- 拒绝 `file://`、`ftp://`、`gopher://` 等一切非 HTTP(S) 协议。
- 拒绝带用户名的 URL（`https://user:pass@host/...`）。
- 拒绝含反斜杠、空白字符、超长（>2048）的地址。
- 拒绝单标签主机名（如 `intranet`、`metadata`）；主机名必须包含 `.`。
- 拒绝 `localhost` 及其子域。
- 端口必须是 `1–65535` 的整数；缺省时按协议取 443/80。

### 5.2 IP 与 DNS 校验

- 解析域名的**全部 A/AAAA 记录**；任意一条命中以下范围即整体拒绝：
  - 回环：`127.0.0.0/8`、`::1`；
  - 私网：`10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`、`fc00::/7`；
  - 链路本地：`169.254.0.0/16`、`fe80::/10`；
  - 未指定地址：`0.0.0.0`、`::`；
  - 广播/组播/保留地址：`255.255.255.255`、组播段、`is_reserved`；
  - 云厂商元数据地址：`169.254.169.254`。
- 判定使用 `ipaddress` 的 `is_global` 作为总闸门，再叠加上述显式范围；只要不是全球可路由地址，一律拒绝。
- 解析失败返回 502/`60002`（“无法解析该地址”），不暴露内部 DNS 信息。
- 如果域名同时解析到公网和私网地址，整体拒绝，不做“取第一个公网即可”的放行。

### 5.3 DNS rebinding 防护

- 校验通过的 IP 会被**固定到实际 TCP 连接**：`httpx` 的 transport 使用 `httpcore` 自定义 `network_backend`，连接目标直接是已校验 IP，底层不会再次解析域名。
- 原域名保留在请求 URL 中，用于 TLS SNI、证书校验与 `Host` 头；非标准端口会带上端口。
- 关闭环境变量代理（`trust_env=false`），避免 `HTTP_PROXY` 绕过校验。

### 5.4 重定向

- 关闭自动跟随（`follow_redirects=false`）。
- 上游返回任意 `3xx` 时直接返回 422/`60008`，不会再去请求 `Location` 指向的地址。

### 5.5 错误信息

- 所有地址类拒绝统一为 HTTP 422、业务码 `60008`、文案“该地址不被允许”。
- 不区分“回环 / 私网 / 元数据 / 协议不对 / 端口非法 / 重定向”，避免攻击者据此探测内网结构。
- 上游响应体不回传，只根据状态码与结构化错误字段给出可读分类。

## 6. 错误码

| 业务码 | HTTP | 文案 | 触发场景 |
|---|---|---|---|
| `60001` | 422 | AI 配置参数不合法 | 缺少 `base_url`/模型/密钥；上游返回其他 4xx |
| `60002` | 502 | AI 服务网络不可达 | DNS 解析失败、连接失败 |
| `60003` | 422 | AI 密钥无效或无权限 | 上游 401/403 |
| `60004` | 422 | AI 模型不存在 | 上游 404，或错误体表明模型不存在 |
| `60005` | 429 | AI 调用额度已达上限 | 当日调用/token 超限 |
| `60006` | 503 | AI 配置功能未启用 | 未配置 `AI_CONFIG_ENCRYPTION_KEY` |
| `60007` | 429 | AI 配置修改过于频繁 | 写接口每用户每小时超过 `AI_CONFIG_WRITE_LIMIT_PER_HOUR` |
| `60008` | 422 | 该地址不被允许 | 命中第 5 节任一限制，或上游返回 3xx |
| `60009` | 429 | 平台 AI 今日算力已用尽 | 走平台 key 的调用触及全局日预算；见 `40-platform-ai.md` |

## 7. 部署配置

| 环境变量 | 默认 | 说明 |
|---|---|---|
| `AI_CONFIG_ENCRYPTION_KEY` | 空 | Fernet 密钥或口令；为空时 BYOK 不可用 |
| `AI_PROBE_TIMEOUT_SECONDS` | `10.0` | 连通性探测超时 |
| `AI_CONFIG_WRITE_LIMIT_PER_HOUR` | `20` | 每用户每小时写配置次数 |
| `AI_HTTP_ALLOWED_HOSTS` | 空 | 允许走 `http` 的主机名白名单，逗号分隔；**私网/回环 IP 仍会被拒绝** |
| `AI_DAILY_CALL_LIMIT` | `100` | 每用户每日调用次数，0 表示不限 |
| `AI_DAILY_TOKEN_LIMIT` | `100000` | 每用户每日 token 上限，0 表示不限 |

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v0.3.10 | 2026-11-07 | 首次成文；`base_url` 增加 SSRF/DNS rebinding 防护：仅 https（http 白名单）、全量 A/AAAA 校验、拒绝私网/回环/链路本地/元数据地址、固定连接 IP、关闭重定向与代理、统一 `60008`；补充 `60001–60008` 错误码与部署配置说明 |
