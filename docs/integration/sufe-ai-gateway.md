# 上海财经大学 AI 网关（TokenHub / New API）接入说明

> **当前状态：暂不接入（2026-11-12）**
>
> 公网实测该网关 443 端口在 TLS 握手成功后对 HTTP 请求零响应（15 秒后由对端 `close_notify`），且甲方反馈校园网内使用也频繁返回 500。因此平台算力继续走用户自带 key（BYOK）与超管自行配置的商业 API，**暂不接入财大网关**。
>
> 下方第 2、3、7 节的接入参数仅作历史资料保留，**请勿按本文档直接接入**。若将来重启接入，必须先用第 8 节的复验清单在同一环境下复测通过。

- 查证时间：2026-11-11 14:35–14:45（Asia/Shanghai；接口契约查证）、2026-11-12（公网可用性实测）
- 查证对象：`https://newapi.sufe.edu.cn`
- 查证方式：本机 `curl` + 公网 DNS/PTR + 渲染后的文档页（Apifox 文档）+ 未登录接口探测
- 约束：全程只读。未使用、未伪造任何真实 API Key；未改动 OfferPilot 代码、未提交、未部署
- 结论适用范围：本文件只描述网关契约。OfferPilot 侧字段名以当前仓库代码为准，见第 7 节

---

## 0. 结论速览

**接入决策：暂不接入（2026-11-12）。** 接口契约在 2026-11-11 已查清，但 2026-11-12 从公网服务器实测不可用：443 端口 TLS 握手正常、HTTP 请求零响应，15 秒后对端主动 `close_notify`；甲方同时反馈校园网内使用也频繁 500。详见第 8 节。下表是 2026-11-11 的**契约结论**，不代表当前可用性。

| 项目 | 结论 |
|---|---|
| 接入状态 | **暂不接入（2026-11-12）**。公网 443 无 HTTP 响应 + 校内 500 频发，见第 8 节 |
| 站点可达性（2026-11-11） | 当日可达。`/docs/`、`/api/status`、`/api/pricing` 均 200；`/v1/models` 与 `/v1/chat/completions` 无 Key 时 401。**2026-11-12 复测 443 已不可用** |
| 是否只能校园网 | **否**。2026-11-11 从非校园网出口（上海联通 `58.247.237.73`）可访问。但 2026-11-12 从公网服务器访问时 443 无响应 |
| 登录要求 | 文档、状态、模型价格公开；创建令牌需要「校园统一身份登录」（`login.sufe.edu.cn` SSO） |
| Base URL | `https://newapi.sufe.edu.cn/v1`（OpenAI 兼容）。根地址 `https://newapi.sufe.edu.cn` 只用于 Anthropic 兼容的 `/v1/messages` |
| 鉴权 | `Authorization: Bearer <令牌>`，令牌在控制台 `/keys` 创建 |
| Chat 路径 | `POST https://newapi.sufe.edu.cn/v1/chat/completions` |
| 模型总数 | 公开清单 **4 个**：2 个对话模型 + 1 个向量模型 + 1 个重排模型 |
| 上下文长度 | 两个对话模型均为 256,000（`content_length: 256000`） |
| 输入/输出计费 | **不区分**。`model_ratio=1`、`completion_ratio=1`、`billing_mode=token_equal` |
| 流式 | 支持（`stream: true`，SSE，`data: [DONE]` 结束） |
| `response_format` | **未获取到**。官方请求 schema 未列出，未用真实 Key 验证，不能当作已支持 |
| RPM/TPM/并发 | **未获取到**。站点公开文档只给了通用 HTTP 状态码，没有速率限制表 |
| 单请求 `max_tokens` 上限 | 文档只写「受模型上下文长度限制」，没有显式上限；教程给出的输出值不一致（32k / 65536） |
| 公网服务器出网 | **已实测（2026-11-12，`110.40.206.254`）：不可用**。TCP/TLS 正常，HTTP 零响应，见第 8.1 节 |

---

## 1. 站点可达性

> 以下为 2026-11-11 的探测结果。2026-11-12 从公网服务器复测时，443 端口已出现「TLS 握手成功但 HTTP 零响应」，见第 8 节；本节数据仅代表当时状态。

### 1.1 HTTP 探测结果

| 地址 | 方法 | 状态码 | 说明 |
|---|---|---|---|
| `https://newapi.sufe.edu.cn/docs/` | GET | 200 | 前端渲染的文档站（Apifox 托管），HTML 约 82 KB |
| `https://newapi.sufe.edu.cn/api/status` | GET | 200 | 公开站点配置，返回 JSON |
| `https://newapi.sufe.edu.cn/api/pricing` | GET | 200 | 公开模型清单与计费倍率，返回 JSON |
| `https://newapi.sufe.edu.cn/v1/models` | GET | 401 | 需要令牌，返回 `Invalid token` |
| `https://newapi.sufe.edu.cn/v1/chat/completions` | POST | 401 | 需要令牌，返回 `Invalid token` |
| `https://newapi.sufe.edu.cn/chat/completions`（无 `/v1`） | POST | 405 | 该路径不是 API，是前端路由，方法不允许 |
| `https://newapi.sufe.edu.cn/v1/definitely-not-exist` | POST | 404 | 未知 `/v1` 路径返回 **HTML**「页面不存在」，不是 JSON |
| `http://newapi.sufe.edu.cn/docs/` | GET | 301 | 跳转到 HTTPS |

无 Key 时的错误体（`/v1/models`、`/v1/chat/completions` 一致）：

```json
{
  "error": {
    "code": "",
    "message": "Invalid token (request id: 202611110638360075631908268d9d62o6LFgak)",
    "type": "new_api_error"
  }
}
```

响应头里与排障相关的字段：

```
Server: nginx/1.18.0 (Ubuntu)
X-New-Api-Version: 20261110T061009Z-cca797a7e02c
X-Oneapi-Request-Id: 202611110639264170466878268d9d6Z4RtxBnP
Strict-Transport-Security: max-age=31536000
```

- `X-Oneapi-Request-Id` / `X-New-Api-Version` 可用于向上财管理员报障。
- `Set-Cookie: SF_cookie_325=...; Secure; HttpOnly` 是 WAF 下发的，不是登录态，也不影响 API 调用。
- 响应中没有 `X-RateLimit-*` 头（至少匿名请求没有），因此无法从响应头读出限速额度。

### 1.2 TLS

| 项目 | 值 |
|---|---|
| TLS 版本 | Python 客户端协商结果为 TLSv1.2（`ECDHE-RSA-AES128-GCM-SHA256`）；服务端是否支持 TLSv1.3 未单独验证 |
| 证书主体 | `CN=sufe.edu.cn`，`O=上海财经大学`，`C=CN` |
| 签发者 | `GeoTrust TLS RSA CA G1` / DigiCert |
| 有效期 | 2026-10-13 至 2027-04-29 |
| 校验结果 | 系统信任链校验通过（未使用 `-k` 也能正常请求） |

结论：证书是公网 CA 签发，OfferPilot 侧不需要关闭 TLS 校验，也不需要额外导入证书。

### 1.3 DNS / IP / CDN

```
newapi.sufe.edu.cn  A  202.121.140.189
反向解析（PTR）：202.121.140.189 → newapi.sufe.edu.cn
                    同一 IP 还挂着 ai.sufe.edu.cn、llm.sufe.edu.cn、
                    chat.sufe.edu.cn、latex.sufe.edu.cn 等校内服务
```

- 没有观察到 CNAME，也没有第三方 CDN 的典型响应头；`Server: nginx/1.18.0 (Ubuntu)` 更像校内源站直接暴露。
- `202.121.140.189` 属于公网地址（CERNET 上海段），**不是** `10.x` / `172.16-31.x` / `192.168.x` 内网地址。
- 同时存在 AAAA 记录：`2001:da8:800d:100::189`（本机 `curl` 走 IPv4，未实测 IPv6 连通性）。
- 80 端口有监听并 301 到 443。

### 1.4 是否需要登录 / Cookie / 校园网

- **文档、状态、价格接口**：无需登录、无需 Cookie。
- **创建令牌、查看用量、调用任何 `/v1/*`**：需要令牌；令牌由「校园统一身份登录」后的控制台创建。
- **校园网限制**：本次从非校园网出口访问成功（本机私网地址 `10.66.98.96`，公网出口 `58.247.237.73`，上海联通）。因此至少当前**不是**「只允许校园网 IP」的网关。
- 但上财可能对**控制台登录**或**高频调用**做额外策略，这一点无账号无法验证。

---

## 2. 接口形态

### 2.1 Base URL 填什么

| 客户端类型 | Base URL | 说明 |
|---|---|---|
| OpenAI 兼容客户端（OfferPilot、Trae、Dify、Codex） | `https://newapi.sufe.edu.cn/v1` | 官方教程（Trae、Dify、Codex）一致使用该值 |
| Anthropic 兼容客户端（Claude Code） | `https://newapi.sufe.edu.cn` | Claude Code 教程把根地址写入 `ANTHROPIC_BASE_URL`，由客户端自己拼 `/v1/messages` |

**OfferPilot 应填 `https://newapi.sufe.edu.cn/v1`**，原因见 [openai_compatible.py](file:///D:/OfferPilot/backend/ai/providers/openai_compatible.py#L83-L88)：客户端会把 `base_url.rstrip("/") + "/chat/completions"` 作为最终 URL。

- 填 `https://newapi.sufe.edu.cn` → 实际请求 `https://newapi.sufe.edu.cn/chat/completions`，实测 405。
- 填 `https://newapi.sufe.edu.cn/v1/chat/completions` → 会拼成 `.../chat/completions/chat/completions`，404。
- 正确值：`https://newapi.sufe.edu.cn/v1`。

### 2.2 鉴权

```http
Authorization: Bearer <上财令牌>
Content-Type: application/json
```

- 与 OpenAI 官方一致，没有额外的 `X-Api-Key`、`api-key` 或签名参数要求。
- 令牌在 `https://newapi.sufe.edu.cn/keys` 创建，可配置：名称、分组、过期时间、额度上限、模型白名单、IP 白名单。
- 令牌可随时启用/禁用、编辑、删除；禁用或过期后调用会返回 401。

### 2.3 已确认存在的端点

以下路径在未带 Key 时返回 401（而不是 404），说明路由存在：

| 路径 | 兼容协议 |
|---|---|
| `POST /v1/chat/completions` | OpenAI Chat Completions |
| `POST /v1/responses` | OpenAI Responses |
| `POST /v1/messages` | Anthropic Messages（Claude Code 教程使用） |
| `POST /v1/embeddings` | OpenAI Embeddings |
| `POST /v1/rerank` | Jina Rerank |
| `POST /v1/completions` | 旧版 OpenAI Completions |
| `POST /v1/images/generations` | OpenAI Images |

> 说明：`/v1/images/generations` 返回 401 只证明路由存在；当前公开模型清单里没有图像生成模型，实际是否可用未验证。

### 2.4 Chat Completions 请求/响应

请求（官方文档示例）：

```http
POST https://newapi.sufe.edu.cn/v1/chat/completions
Authorization: Bearer <令牌>
Content-Type: application/json

{
  "model": "deepseek-v4-flash",
  "messages": [
    { "role": "user", "content": "Hello!" }
  ]
}
```

响应（官方文档示例，节选）：

```json
{
  "id": "c905a718ec7446f48413bd68b88cac3b",
  "object": "chat.completion",
  "created": 1789358631,
  "model": "deepseek-v4-flash",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "Hello! How can I help you today?",
        "reasoning_content": null,
        "tool_calls": null
      },
      "logprobs": null,
      "finish_reason": "stop",
      "matched_stop": 1
    }
  ],
  "usage": {
    "prompt_tokens": 6,
    "total_tokens": 16,
    "completion_tokens": 10,
    "prompt_tokens_details": null,
    "reasoning_tokens": 0
  },
  "metadata": {
    "weight_version": "default",
    "weight_versions": [{ "version": "default", "start": 0, "end": 10 }]
  }
}
```

与标准 OpenAI 响应的差异（都是**新增字段**，不影响常规解析）：

- `choices[].message.reasoning_content`：推理内容，可能为 `null`。
- `choices[].matched_stop`：命中的停止符。
- `metadata.weight_version` / `weight_versions`：后端权重版本，可忽略。
- `usage.reasoning_tokens`、`usage.prompt_tokens_details`：文档标为必有字段，实际可能为 `null`。

---

## 3. 可用模型清单

来源：`GET https://newapi.sufe.edu.cn/api/pricing`（无需登录），查证时间 2026-11-11 14:40。`pricing_version` 为 `a42d372ccf0b5dd13ecf71203521f9d2`。该接口不翻页（`?p=2` 仍返回同样的 4 个），因此可认为这就是当前公开的全部模型。

| model id | 厂商 | 类型 | 上下文 / 输入 | 支持端点 | 分组 | 计费倍率 |
|---|---|---|---|---|---|---|
| `deepseek-v4-flash` | DeepSeek | 对话、函数调用；**不支持图片输入** | 256,000 | `openai`（`/v1/chat/completions`）、`openai-response`（`/v1/responses`） | `default` | `model_ratio=1`，`completion_ratio=1`，`model_price=0` |
| `qwen3.8-27b` | Qwen | 对话、函数调用、视觉语言模型；**支持图片输入** | 256,000 | `openai`、`openai-responses` | `default` | `model_ratio=1`，`completion_ratio=1`，`model_price=0` |
| `Qwen3-Embedding-8B` | Qwen | 文本向量（默认 4096 维） | 接口字段 `content_length=0`；描述写「最长 32K token 输入」 | `embeddings`（`/v1/embeddings`） | `vip`、`default` | `token_equal`，倍率 1 |
| `Qwen3-Reranker-8B` | Qwen | 重排序（返回 0–1 相关性分数） | 接口字段 `content_length=0`；描述写「每个查询-文档对最长 32K」 | `jina-rerank`（`/v1/rerank`） | `default` | `token_equal`，倍率 1 |

补充：

- 公开清单里还有厂商 `智谱`（id=3），但**没有任何智谱模型**出现在清单中。
- 两个对话模型的标签为「所有模型,对话,函数调用」。
- 计费口径：`group_ratio.default = 1`，全部模型 `billing_mode = token_equal`，`completion_ratio = 1`，即**输入 token 与输出 token 按同一倍率计费，不区分输入/输出单价**。
- 上下文长度存在文档不一致：
  - 价格接口：`content_length = 256000`。
  - Trae 教程：上下文 256k、输出 32k。
  - Dify 教程：上下文 262144、最大 token 65536。
  - 建议按**保守值**配置：上下文 256k，单次输出不超过 32k。

关于「是否确实是四个」：**公开可见的是 4 个，其中只有 2 个能对话**。登录后控制台里是否还有未公开模型、或你的令牌被限制到某个子集，无法在无账号情况下验证；请以 `/keys` 页面和 `/v1/models` 的实际返回为准。

---

## 4. 限速与配额规则

### 4.1 配额

从 `GET /api/status` 读到的公开配置：

| 字段 | 值 | 含义 |
|---|---|---|
| `monthly_grant_enabled` | `true` | 开启每月发放 |
| `monthly_grant_quota` | `100000000` | 每月发放 1 亿 quota |
| `quota_per_unit` | `500000` | 展示换算单位（1 亿 / 50 万 = 200 个展示单位） |
| `price` | `7.3` | 站点展示价格参数，口径以控制台为准 |
| `text_token_billing_enabled` | `true` | 文本按 token 计费 |
| `quota_display_type` | `CUSTOM` | 自定义展示 |

文档（快速开始）原文：

> 说明：每月 1 日刷新额度，可免费领取，领取后的额度永久有效。

**口径冲突提醒**：任务描述里提到「每周约 1 亿 token」，但站点公开配置与文档写的是**每月** 1 亿 quota；本次没有找到「每周」口径。由于所有模型倍率均为 1，1 亿 quota 在这些模型上约等于 1 亿 token。请以账号控制台实际显示为准；如果控制台显示每周刷新，则属于账号级策略，不在公开配置里。

### 4.2 速率限制

- 文档只给了通用 HTTP 状态码表，**没有** RPM、TPM、并发数、单请求 token 上限的具体数值。
- `/api/status`、`/api/pricing` 中也没有速率限制字段。
- 匿名响应头中没有 `X-RateLimit-*` / `Retry-After`。
- 因此：**RPM/TPM/并发限制未获取到**，无法给出数值。唯一能确定的是文档把 429 定义为「请求过于频繁，超过速率限制」。
- 令牌级别可做的限制（文档明确）：额度上限、模型白名单、IP 白名单、过期时间。这些是**账号侧可控限制**，不是全局限速。

### 4.3 单请求 max_tokens

- 文档仅写：「输入标记和生成标记的总长度受模型上下文长度的限制」，没有给出显式 `max_tokens` 上限。
- 教程给出的输出值不一致（Trae 32k、Dify 65536），无法判断网关是否会把超限请求截断或报错。
- 建议：单次请求 `max_tokens` 不超过 32,000，且 `prompt_tokens + max_tokens <= 256,000`。

### 4.4 流式

- 文档明确支持 `stream: true`，按 SSE 返回 `data:` 增量，以 `data: [DONE]` 结束。
- OfferPilot 当前适配器固定发送 `"stream": false`（[openai_compatible.py](file:///D:/OfferPilot/backend/ai/providers/openai_compatible.py#L69-L81)），接入该网关无需改流式逻辑。

### 4.5 错误码约定

官方文档给出的通用表：

| HTTP | 含义（文档原文） |
|---|---|
| 400 | 请求格式错误或不能被服务器理解 |
| 401 | API 密钥验证未通过（含令牌过期） |
| 403 | 一般是权限不足 |
| 404 | 请求的资源未找到，可能访问了不存在的端点 |
| 413 | 请求体太大 |
| 429 | 请求过于频繁，超过速率限制 |
| 500 | 服务器内部错误 |
| 503 | 服务暂时不可用（维护或过载） |

本次实测到的行为：

- 未带 Key 调用 `/v1/models`、`/v1/chat/completions`、`/v1/messages`、`/v1/responses`、`/v1/embeddings`、`/v1/rerank` → **401 + JSON** `{"error":{"code":"","message":"Invalid token ...","type":"new_api_error"}}`。
- 调用不存在的 `/v1/*` 路径 → **404 + HTML**「页面不存在」。
- 调用不带 `/v1` 的 `/chat/completions` → **405 + HTML**。

**未获取到**：额度耗尽、模型不存在、超频（429）这三种情况在本网关下的具体 JSON 错误体与业务错误码。原因是它们都需要一个有效令牌才能触发，而本次不允许使用或伪造真实 Key。可以确认的是 401 的结构为 `error.message` + `error.type` + `error.code`（`code` 为空字符串），与 New API 通用错误结构一致。

排障建议：客户端不要假设所有错误都是 JSON；404/405 可能返回 HTML，需要按状态码兜底。

---

## 5. 与 OpenAI 的兼容性

### 5.1 文档显式支持的请求字段

来自官方「通用聊天」OpenAPI：

| 字段 | 文档是否列出 | 备注 |
|---|---|---|
| `model` | 是 | 必填 |
| `messages` | 是 | 必填，`role` + `content` |
| `temperature` | 是 | 文档类型写成 `integer`，实际按 OpenAI 语义传 `0–2` 的小数即可（文档笔误可能性大） |
| `top_p` | 是 | 文档同样写成 `integer`，建议按 `number` 传 |
| `n` | 是 | 生成几个候选 |
| `stream` | 是 | SSE 流式 |
| `stop` | 是 | 最多 4 个停止序列 |
| `max_tokens` | 是 | 受上下文总长度限制 |
| `presence_penalty` | 是 | -2.0 ~ 2.0 |
| `frequency_penalty` | 是 | -2.0 ~ 2.0 |
| `logit_bias` | 是 | 文档类型为 `null`，实际是否透传未验证 |
| `user` | 是 | 最终用户标识 |

### 5.2 文档没有列出的字段

以下字段**未出现在官方请求 schema 中**，本次也无法用真实 Key 验证，接入时不要依赖：

- `response_format`（JSON mode / JSON Schema）
- `tools` / `tool_choice` / `parallel_tool_calls`
- `seed`、`logprobs`、`top_logprobs`
- `reasoning_effort`、`thinking`
- `max_completion_tokens`（请用 `max_tokens`）

补充：模型标签含「函数调用」，响应 schema 里也有 `tool_calls` 字段，说明**函数调用大概率可用**，但请求侧的 `tools` 没有写进文档，属于「可能支持、未确认」。

### 5.3 兼容性结论

- **请求体**：与 OpenAI `/chat/completions` 基本一致，常用字段（`model`、`messages`、`temperature`、`max_tokens`、`stop`、`stream`）都有文档支持。
- **响应体**：标准字段完整（`id`、`object`、`created`、`model`、`choices`、`usage`），额外增加 `reasoning_content`、`matched_stop`、`metadata`，不会破坏标准客户端。
- **不兼容点**：错误响应在 404/405 时是 HTML；`response_format` 未确认；`temperature`/`top_p` 的文档类型写错；`usage` 中多了 `reasoning_tokens`。
- 对 OfferPilot 而言：当前适配器只读 `choices[0].message.content` 和 `usage.prompt_tokens/completion_tokens/total_tokens`，与上述响应完全兼容。

---

## 6. 服务端出网判断（110.40.206.254 能否访问）

### 6.1 已确认的事实

1. `newapi.sufe.edu.cn` 解析到 `202.121.140.189`，是**公网 IP**，不是内网地址。
2. 反向解析指向 `newapi.sufe.edu.cn`，同一 IP 上还有多个 `*.sufe.edu.cn` 服务，说明是学校对外发布区，不是纯内网机器。
3. 从**非校园网**出口（上海联通 `58.247.237.73`）可以正常访问 `/api/status`、`/api/pricing`、`/docs/`，TLS 校验通过。
4. 80 端口有监听并 301 到 443，说明有对外 Web 入口。
5. 没有观察到 CDN CNAME，也没有「仅校园网」的拦截页或 403。

### 6.2 结论（2026-11-11 的预判，已被 2026-11-12 实测推翻）

**2026-11-11 预判：从公网服务器 `110.40.206.254` 大概率可以访问，但当时未实测。**

**2026-11-12 实测结果：不可用。** 从 `110.40.206.254` 访问时 TCP 443 与 TLS 握手均正常，但 HTTP 请求零响应，15 秒后对端 `close_notify`（`curl` rc=52/28）；同一测试机访问 `api.deepseek.com`、百度均正常。详见第 8 节。本节 6.1 的事实仍然成立，但不足以推出「可用」，请以第 8 节为准。

当时预判的理由：域名是公网地址、入口对公网开放、非校园网出口已验证可访问，且 API 鉴权只依赖 Bearer 令牌，没有看到 IP 白名单式的全局拦截。

剩余不确定性：

- 上财 WAF 可能对云厂商 IP 段有单独策略（响应头有 `X-WAF-CLIENT-IP`，说明前面有 WAF）。
- 学校网络策略可能随时调整为「仅校园网/VPN」，这属于运营策略，不是接口契约。
- 如果服务器使用内部 DNS，解析结果可能不同；OfferPilot 的 SSRF 防护要求解析结果必须是公网地址（见 [ssrf.py](file:///D:/OfferPilot/backend/app/core/ssrf.py#L60-L71)），一旦解析到内网 IP 会被拒绝并返回 60008。

### 6.3 探测命令（2026-11-12 已实测，结论见第 8 节）

2026-11-12 已在 `110.40.206.254` 上执行过同类探测，结果为 443 无 HTTP 响应（见第 8.1 节）。以下命令保留为将来复验时的最小检查集，完整清单见第 8.4 节。

在 `110.40.206.254` 上执行：

```bash
# 1. DNS 与连通性
getent hosts newapi.sufe.edu.cn
curl -sS -o /dev/null -w 'status=%{http_code} ip=%{remote_ip} time=%{time_total}\n' \
  https://newapi.sufe.edu.cn/api/status --max-time 10

# 2. 带令牌的模型列表（把 <TOKEN> 换成上财控制台创建的令牌）
curl -sS https://newapi.sufe.edu.cn/v1/models \
  -H "Authorization: Bearer <TOKEN>" --max-time 10

# 3. 最小对话请求
curl -sS https://newapi.sufe.edu.cn/v1/chat/completions \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"model":"deepseek-v4-flash","messages":[{"role":"user","content":"ping"}],"max_tokens":8}' \
  --max-time 20
```

判定：

- `status=200` → 网络可达，可进入接入评估；仍需按第 8.4 节复验稳定性，不能据此直接接入。
- 连接超时 / `Could not connect` → 服务器侧被限制，需要学校 VPN 或代理，此时 OfferPilot 会返回 60002。
- `status=403` 且返回 HTML → 可能是 WAF 拦截云 IP，需要联系上财管理员加白。
- DNS 解析到 `10.x` / `192.168.x` → OfferPilot 的 SSRF 校验会拒绝（60008），需要改用公网 DNS 或让学校提供公网解析。

---

## 7. 可直接填进 OfferPilot 的配置

### 7.1 字段来源（已核对代码）

| 位置 | 字段 | 说明 |
|---|---|---|
| `backend/ai/config.py` | `AI_PROVIDER`、`AI_BASE_URL`、`AI_MODEL` | 服务端预生成/批处理用的模型配置 |
| `backend/ai/config.py` → `PROVIDER_PRESETS["openai"]` | `key_env = OPENAI_API_KEY` | 服务端 provider 从该环境变量读密钥 |
| `backend/ai/providers/base.py` | `settings.base_url or preset.base_url` | `AI_BASE_URL` 会覆盖预设地址 |
| `backend/ai/providers/openai_compatible.py` | `base_url + "/chat/completions"` | 因此 base_url 必须带 `/v1` |
| `backend/app/services/ai_config.py` | `provider`、`base_url`、`model_name`、`api_key` | 用户级 BYOK，落 `user_ai_configs`（密文存储） |
| `backend/app/schemas/ai.py` | 同时接受 `base_url`/`baseUrl`、`model_name`/`model`、`api_key`/`apiKey` | 前端 camelCase 与后端 snake_case 都可用 |

### 7.2 方式 A：服务端环境变量（仅影响预生成/批处理链路）

在 `backend/.env` 中追加或修改：

```dotenv
# 使用 OpenAI 兼容 provider，地址指向校内网关
AI_PROVIDER=openai
AI_BASE_URL=https://newapi.sufe.edu.cn/v1
AI_MODEL=deepseek-v4-flash

# provider=openai 时从该变量读取密钥（不要提交到仓库）
OPENAI_API_KEY=<上财令牌>
```

注意：

- 这里只影响 `resolve_server_provider()`，它明确标注「仅供预生成脚本/管理端批处理使用，不用于用户请求」。
- 用户请求走 BYOK（方式 B），不会读取这组环境变量。
- `AI_PROVIDER` 支持 `openai`、`deepseek`、`qwen`、`ollama`、`auto`、`none`；填 `openai` 才会使用 `OPENAI_API_KEY` 和 `AI_BASE_URL`。
- `AI_BASE_URL` 末尾不要带 `/chat/completions`，也不要漏掉 `/v1`。

### 7.3 方式 B：用户级 BYOK 接口（推荐，用户请求实际走这条）

```http
PUT /api/v1/ai/config
Authorization: Bearer <OfferPilot 登录 JWT>
Content-Type: application/json

{
  "provider": "openai-compatible",
  "base_url": "https://newapi.sufe.edu.cn/v1",
  "model_name": "deepseek-v4-flash",
  "api_key": "<上财令牌>"
}
```

说明：

- `provider` 可写 `openai-compatible` 或 `openai`，后端会归一化为 `openai-compatible`。
- `model_name` 也可写成前端字段 `model`；`base_url` 可写成 `baseUrl`；`api_key` 可写成 `apiKey`。
- 保存前后端会真实请求 `{base_url}/chat/completions`，`max_tokens=1`，超时 10 秒；失败不落库。
- 需要服务端已配置 `AI_CONFIG_ENCRYPTION_KEY`，否则返回 60006。
- 连通性测试也可单独调用：`POST /api/v1/ai/config/test` 或 `POST /api/v1/ai/test`，请求体同上，不落库。

保存成功后的返回（节选）：

```json
{
  "code": 0,
  "data": {
    "configured": true,
    "provider": "openai-compatible",
    "base_url": "https://newapi.sufe.edu.cn/v1",
    "model_name": "deepseek-v4-flash",
    "key_hint": "AB12",
    "status": "ACTIVE"
  }
}
```

### 7.4 方式 C：个人中心界面

个人中心 → AI 设置 → 服务商选择「OpenAI 兼容」：

| 表单项 | 填写值 |
|---|---|
| 服务商 | `OpenAI 兼容` |
| 接口地址 | `https://newapi.sufe.edu.cn/v1` |
| 模型 | `deepseek-v4-flash`（或手填 `qwen3.8-27b`） |
| API Key | 上财控制台创建的令牌 |

前端模型下拉默认是 `gpt-4o-mini`，需要手动改成上财的 model id；该下拉支持手填。

### 7.5 模型选择建议

| 场景 | 模型 | 理由 |
|---|---|---|
| OfferPilot 报告、学习规划、AI 助手、内容审核 | `deepseek-v4-flash` | 纯文本、函数调用、256k 上下文，官方教程默认模型 |
| 需要图片输入 | `qwen3.8-27b` | 官方明确「支持图片输入」 |
| 语义检索 / 资源匹配 | `Qwen3-Embedding-8B` | `/v1/embeddings` |
| 检索结果精排 | `Qwen3-Reranker-8B` | `/v1/rerank` |

> OfferPilot 当前没有图片输入、向量检索、重排链路，实际只需用到 `deepseek-v4-flash`。

### 7.6 与 OfferPilot 现有约束的匹配情况

- **SSRF**：`https://newapi.sufe.edu.cn/v1` 是 https，解析到公网 IP `202.121.140.189`，可以通过 [ssrf.py](file:///D:/OfferPilot/backend/app/core/ssrf.py#L101-L120) 的校验，不需要加入 `AI_HTTP_ALLOWED_HOSTS`。
- **base_url 长度**：schema 限制 255 字符，该地址 31 字符，满足。
- **超时**：BYOK 探测 10 秒；正文调用由 `AI_TIMEOUT_SECONDS` 控制（默认 20 秒）。校内网关延迟低，通常足够；如遇到长回答超时，再调大。
- **流式**：OfferPilot 当前固定非流式，网关支持非流式，无需改动。
- **额度**：上财侧是账号级 1 亿/月；OfferPilot 侧还有每用户每天 100 次调用 / 100,000 token 的应用内限制（`ai_daily_call_limit`、`ai_daily_token_limit`），以及 `AI_MAX_TOKENS_PER_USER_DAY=60000`。两层额度相互独立，不要混淆。

### 7.7 最小验证命令（本地，使用真实令牌）

```bash
TOKEN="<上财令牌>"

# 1. 模型列表
curl -sS https://newapi.sufe.edu.cn/v1/models \
  -H "Authorization: Bearer $TOKEN"

# 2. 非流式对话
curl -sS https://newapi.sufe.edu.cn/v1/chat/completions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-v4-flash",
    "messages": [{"role":"user","content":"只回复 OK"}],
    "temperature": 0.2,
    "max_tokens": 16,
    "stream": false
  }'

# 3. 流式对话
curl -N https://newapi.sufe.edu.cn/v1/chat/completions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-v4-flash",
    "messages": [{"role":"user","content":"数到 5"}],
    "stream": true
  }'
```

---

## 8. 可用性实测与接入结论（2026-11-12）

### 8.1 公网实测：腾讯云 `110.40.206.254`

测试时间：2026-11-12（Asia/Shanghai）。测试机：腾讯云服务器，公网出口 `110.40.206.254`。全程只读探测，未使用任何真实令牌。

| 检查项 | 结果 | 说明 |
|---|---|---|
| DNS 解析 | 正常 | `newapi.sufe.edu.cn` → `202.121.140.189`；另有 AAAA `2001:da8:800d:100::189` |
| TCP 443 建连 | 成功，5 ms | 三次握手正常，端口有监听 |
| TLS 握手 | 成功，43 ms | 协商 TLS 1.2；证书主体「上海财经大学 / sufe.edu.cn」，系统信任链校验通过 |
| TLS 1.3 | 不支持 | 强制 `--tlsv1.3` 时对端只接受 1.2，握手失败 |
| HTTP 请求（`/`） | **零响应** | 请求已发出，对端 15.0 秒时主动 `close_notify`，未返回任何状态行/响应头/响应体 |
| HTTP 请求（`/v1/models`） | **零响应** | 与 `/` 表现一致 |
| 强制 HTTP/1.0 | **零响应** | 排除 HTTP/2 或 keep-alive 兼容性问题 |
| `curl` 退出码 | `52` / `28` | `52` = Empty reply from server；`28` = 操作超时 |
| 80 端口 | 0.02 s 返回 301 | 同一 IP 的 80 端口正常，说明主机与网络路径本身没问题 |
| 链路质量 | `mtr` 0% 丢包，avg 4.7 ms | 路径无丢包、无明显抖动 |
| 对照组 `api.deepseek.com` | 0.12 s 返回 401 | 同机出网、TLS、HTTP 均正常 |
| 对照组百度 | 200 | 同上，排除测试机网络问题 |

### 8.2 甲方反馈

甲方补充：**在校园网内使用该网关也经常返回 500**。即校内侧调用本身也不稳定，不只是公网出口的问题。

### 8.3 结论：暂不接入（2026-11-12）

综合 8.1 与 8.2，判断如下：

- **不是本机网络问题**：同机对照组（`api.deepseek.com`、百度）正常，`mtr` 0% 丢包。
- **不是 DNS 问题**：解析结果正确，且 80 端口同一 IP 正常响应 301。
- **不是源 IP 被封**：TCP 与 TLS 都能完成，说明连接层未被拦截。
- **是对方 443 的后端/网关稳定性问题**：TLS 之后没有 HTTP 响应，且校内也有 500 频发。

因此平台算力继续走用户自带 key（BYOK）与超管自行配置的商业 API，**暂不接入财大网关**。本文档第 2、3、7 节参数保留，仅作将来复评时的资料，不作为当前推荐配置。

### 8.4 将来复验清单

若对方修复并希望重新接入，先在**与线上相同环境**（同一台公网服务器）用同一套探测复验，全部通过再进入接入评估：

1. `dig newapi.sufe.edu.cn` 解析结果与预期一致（含 AAAA 记录）。
2. `curl -v --max-time 10 https://newapi.sufe.edu.cn/`：能拿到完整 HTTP 响应（任意状态码均可），**不能**是零响应/`Empty reply`。
3. `curl --max-time 10 https://newapi.sufe.edu.cn/v1/models -H "Authorization: Bearer <令牌>"`：返回 JSON 模型列表（200），且包含 `deepseek-v4-flash` 等预期模型。
4. 非流式最小对话：`POST /v1/chat/completions`，`stream: false`，`max_tokens: 16`，能拿到 200 与 OpenAI 兼容响应体。
5. 流式最小对话：`stream: true`，能收到 SSE 增量并以 `data: [DONE]` 结束。
6. 连续 10 次调用：无 5xx、无零响应，记录 P50/P95 延迟与失败率。
7. 校园网内由甲方复测：同样连续调用 10 次，确认不再频繁 500。
8. 以上全部通过后，才在 `platform_ai_configs` 中评估接入；任一项失败则维持「暂不接入」，并把新证据补回本节。

---

## 9. 未获取到的信息（明确列出，未猜测）

| 项目 | 状态 | 原因 |
|---|---|---|
| `/v1/models` 的实际返回 | 未获取到 | 需要有效令牌；本次不允许使用真实/他人 Key |
| 登录后是否存在额外模型 | 未获取到 | 需要上财统一身份账号 |
| RPM / TPM / 并发上限 | 未获取到 | 官方文档与公开接口均未给出 |
| 单请求 `max_tokens` 硬上限 | 未获取到 | 文档只写受上下文限制；教程数值互相矛盾 |
| 额度耗尽的具体错误体与业务码 | 未获取到 | 需要有效令牌并把额度用尽 |
| 模型不存在的具体错误体 | 未获取到 | 需要有效令牌 |
| 429 的具体错误体与 `Retry-After` | 未获取到 | 需要有效令牌并触发限速 |
| `response_format` 是否支持 | 未获取到 | 文档未列出，无 Key 无法实测 |
| `tools` / `tool_choice` 是否支持 | 未获取到 | 文档未列出请求字段；仅有响应 `tool_calls` 与「函数调用」标签作为间接证据 |
| 从 `110.40.206.254` 是否可达 | **已实测，不可用（2026-11-12）** | TCP/TLS 正常，HTTP 零响应，见第 8.1 节 |
| 「每周 1 亿」口径 | 未找到 | 公开配置与文档均为「每月 1 亿」，未见每周口径 |
| 智谱模型 | 未获取到 | 厂商存在但公开清单无模型 |

---

## 10. 参考来源

- 文档首页：`https://newapi.sufe.edu.cn/docs/`
- 快速开始（含登录、创建令牌、领取额度）：`https://newapi.sufe.edu.cn/docs/doc-9422658.md`
- HTTP 状态码：`https://newapi.sufe.edu.cn/docs/doc-9422661.md`
- 通用聊天（OpenAPI）：`https://newapi.sufe.edu.cn/docs/api-514641564.md`
- Responses 接口：`https://newapi.sufe.edu.cn/docs/api-514641155.md`
- Trae 教程（base URL、上下文/输出）：`https://newapi.sufe.edu.cn/docs/doc-9489718.md`
- Dify 教程（base URL、上下文/最大 token）：`https://newapi.sufe.edu.cn/docs/doc-9493665.md`
- Codex 教程（`/v1` + Responses）：`https://newapi.sufe.edu.cn/docs/doc-9422663.md`
- Claude Code 教程（根地址 + Anthropic 协议）：`https://newapi.sufe.edu.cn/docs/doc-9480367.md`
- 公开状态：`https://newapi.sufe.edu.cn/api/status`
- 公开价格与模型：`https://newapi.sufe.edu.cn/api/pricing`
- 文档索引：`https://newapi.sufe.edu.cn/docs/llms.txt`

OfferPilot 侧参考：

- [config.py](file:///D:/OfferPilot/backend/ai/config.py#L29-L59)：provider 预设与密钥环境变量
- [base.py](file:///D:/OfferPilot/backend/ai/providers/base.py#L58-L95)：服务端 provider 解析
- [openai_compatible.py](file:///D:/OfferPilot/backend/ai/providers/openai_compatible.py#L69-L99)：URL 拼接与请求体
- [ai_config.py](file:///D:/OfferPilot/backend/app/services/ai_config.py#L84-L160)：BYOK 保存与连通性探测
- [ai.py](file:///D:/OfferPilot/backend/app/routers/ai.py#L22-L54)：`/api/v1/ai/config` 路由
- [ssrf.py](file:///D:/OfferPilot/backend/app/core/ssrf.py#L60-L120)：外发地址安全校验
