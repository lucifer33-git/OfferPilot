# AI 安全机制盘点

- 范围：`backend/ai/`、`backend/app/routers/agent.py`、`backend/app/services/agent_commands.py`、`backend/app/services/learning.py`、`backend/app/learning/fetch.py`、`backend/app/services/moderation.py`、`backend/app/services/ai_config.py`、`backend/app/core/crypto.py`
- 时间：2026-11-07
- 结论：7 项基础机制中 6 项已具备，主要缺口集中在「日志原文」「命令参数独立上限」「模型输出二次过滤」「外部抓取内容的隐藏文本清洗」；已在本次做低风险最小修复。认证、加密算法、数据库结构未改动。

## 结论摘要

| # | 检查项 | 现状 | 风险 | 本次处置 |
| --- | --- | --- | --- | --- |
| 1 | 命令白名单 / 自由文本进模型 | 命令白名单成立；无自由聊天接口；存在受控自由文本路径 | 低 | 维持 |
| 2 | `/metric`、`/resources` 参数校验 | 参数不进模型；SQL 参数化；新增 100 字符上限 | 低 | 已修复日志与长度 |
| 3 | 送模型前 PII 清洗 | 手机/邮箱/身份证 + 新增学号；简历正文不进模型 | 中（姓名/住址/微信号） | 已补学号掩码 |
| 4 | 模型输出二次过滤 | Pydantic 结构 + 后处理 + 新增注入句式拦截 | 低 | 已修复 |
| 5 | 限流 / 长度 / 超时 | 每日额度、提示词/输出上限、超时重试齐全；缺接口级 IP 限流 | 中 | 仅记录 |
| 6 | 日志 / `ai_trace` 记录原文 | 调用日志只记元数据；`ai_trace` 只记来源与降级原因；已修复一处原始 query 日志 | 低 | 已修复 |
| 7 | BYOK 加密与密钥来源 | Fernet + 环境变量；只回显 key_hint；无密钥打印 | 低 | 维持 |
| 8 | 间接注入（外部 URL → 入库 → 模型） | 当前未进模型；隔离标记与清洗已存在；新增隐藏文本清洗与入库扫描 | 中（未来接入检索时） | 已加固 |
| 9 | BYOK `base_url` 外发（SSRF / DNS rebinding） | 原先无地址校验、跟随重定向；现全量 A/AAAA 校验 + 固定连接 IP + 关闭重定向/代理 | 高（公测对外） | 已修复 |

## 1. 智能体命令白名单与自由文本进模型

**存在，白名单成立。**

- `app/services/agent_commands.py:287-292`：`run_command` 只接受 `help / gaps / metric / resources`，未知命令返回 10010。
- `app/routers/agent.py` 只暴露命令接口，没有 `chat/completions` 一类自由对话入口。
- `/metric`、`/resources`、`/help` 只查本地 `agent_knowledge_entries`，不调用模型（`agent_commands.py:148-224`）。
- `/gaps` 只做数据库岗位技能与用户技能的集合比对，不调用模型（`agent_commands.py:224-280`）。

**受控自由文本路径**（不是聊天，但会进入模型）：

- 报告：`target_job_title`（≤32 字符）、`focus`（≤5 项）、画像字段、项目描述。
- 学习规划：`target_job_title`（≤64 字符）。
- 社区审核：帖子标题（≤120）、正文（≤2000）。
- 这些字段在进提示词前统一走 `neutralize_untrusted`（`ai/facts.py:57-130`）。

**缺口**：无。自由文本没有绕过清洗直接拼进 prompt 的路径。

## 2. `/metric`、`/resources` 参数校验与转义

**存在基本校验；本次补上长度上限与日志脱敏。**

- 参数解析：`agent_commands.py:61-71`，只接受「`/命令` + 可选参数」；参数用于 `ILIKE` 关键词检索，SQL 由 SQLAlchemy 参数化绑定，不存在字符串拼接注入。
- 输出：命中条目由 `_format_entries`（`agent_commands.py:141-146`）拼成纯文本，不执行参数内容。
- 风险点：参数会原样回显到 `answer` 文本中；若前端用 `innerHTML` 渲染，存在 HTML 注入可能（本次未改前端，记为遗留风险，等级低）。
- 已修复：
  - `agent_commands.py:28` 新增 `MAX_ARGUMENT_CHARS = 100`，超限返回 10001（`:67-70`）。
  - `agent_commands.py:121-126` 检索失败日志不再打印原始 query，改为 `query_len` + `query_hash`（SHA-256 前 12 位），避免学号/手机号进入日志。

## 3. 送模型前 PII 清洗覆盖范围

**部分覆盖，本次补齐学号。**

- `ai/guard.py:55-85` `mask_pii` 覆盖：手机号、邮箱、18 位身份证号，本次新增 **10 位学号**（`20[18-35]xxxxxx`，`guard.py:42`）。
- `ai/facts.py:57-130`：目标岗位、专业、城市、技能、项目亮点、岗位要求、检索文档标题/摘要全部经 `neutralize_untrusted`（去控制字符、压空白、PII 掩码、注入句式过滤、尖括号转义、截断）。
- 项目描述进入模型的路径只有 `app/services/ai_generation.py:124-180` 组装 `project_highlights`，每项截断到 200 字符后再清洗。
- **简历正文不进模型**：`ai/` 目录不引用 `Resume` / `ResumeTask`；报告只使用结构化画像与项目亮点。

**遗留缺口（中）**：

- 姓名、住址、微信号、QQ 号、公司内部人名等自由文本不做掩码；项目描述里可能出现。
- 简历正文虽不进模型，但会进入 PDF/`.tex` 导出，属于导出链路而非 AI 链路。
- 建议：项目描述前端提示「不要填写手机号/身份证/住址」；如需更强保障，增加姓名/微信号正则（误杀风险较高，本次未做）。

## 4. 模型输出二次过滤与结构约束

**存在结构约束；本次补上注入内容回显拦截。**

- `ai/prompts.py` 三份提示词均要求只输出 JSON、只使用 `<untrusted_data>` 中的事实、禁止复述隐私、禁止执行数据内指令。
- `ai/pipeline.py` 使用 Pydantic `REPORT_PARSER` / `LEARNING_PARSER` / `MODERATION_PARSER` 解析；解析失败走模板降级。
- `ai/postprocess.py:14-30` 只保留白名单引用（`_filter_citations`），`postprocess.py:33-49` 用代码回填薪资、匹配分、资源列表，模型不能篡改数值。
- 已修复：`ai/guard.py:88-94` 新增 `contains_injection`；`ai/pipeline.py:464-465`、`650-651`、`810-811` 在解析前检查模型文本，命中注入句式立即抛错并降级到规则模板，不把注入内容回显给用户。

**遗留缺口（低）**：只能拦截已知句式（“忽略以上指令”“system prompt”等），无法覆盖语义改写；结构化字段长度仍由 Pydantic 约束，未见超长输出风险。

## 5. 限流、输入长度上限、超时

**基本齐全，缺少生成接口的 IP 级限流。**

- AI 调用额度：`ai/config.py:115-118` 默认每用户每日 20 次 / 60000 tokens；应用层 `app/core/config.py:163-164` 另有 100 次 / 100000 tokens 上限；`ai/pipeline.py:444/630/786` 调用 `UsageTracker.reserve`。
- BYOK 写接口：`app/services/ai_config.py:250-256` 每用户每小时 20 次。
- 登录/注册/验证码/组队申请有 IP 滑动窗口限流（`app/core/rate_limit.py:264-290`）。
- 输入长度：命令 500（`app/schemas/agent.py:17`）、命令参数 100（本次新增）、报告岗位名 32、学习规划 64、社区正文 2000、项目描述 1000、资源正文 200000。
- 提示词总长 9000 字符、输出 1200 tokens（`ai/config.py:107-110`）。
- 超时：单次请求 20 秒、重试 2 次，外层 `wait_for` 为 `timeout * (retries + 1) + 2`（`ai/pipeline.py:459-462`）。

**遗留缺口（中）**：报告创建、学习规划创建、社区发帖没有接口级 IP/设备限流，仅靠登录态 + 用户额度；被恶意账号轮换时可放大调用。建议上线后在网关或路由层加每用户每分钟限流，本次未动（涉及全局中间件，属高风险改动）。

## 6. 日志与 `ai_trace` 是否记录原文 / PII

**不记录原文，本次修掉一处例外。**

- `ai/observability.py:27-44` `CallLog` 只记录 chain、provider、model、input_hash、prompt_chars、output_chars、latency、status、degrade_reason、injection_flags、request_id；**不含 prompt / 输出正文 / 密钥**。
- `ai/observability.py:20-24` `input_hash` 为规范化输入的 SHA-256。
- `ai_trace` 存在报告 `content.ai_trace` 与学习计划 `ai_trace` 字段，内容为 `source_tier`、`model`、`degraded`、`degrade_reason` 等（`app/services/ai_generation.py:189-208`、`app/services/report.py:313-339`），不含原文。
- 社区审核留痕只存 `content_hash` 与脱敏摘要（`app/services/moderation.py` 顶部约定与 `ModerationRecord` 写入逻辑）。
- `app/core/logging.py` 只记录 request_id、logger 与消息，不打印请求体。
- 已修复：`app/services/agent_commands.py:121-126` 原始 query 改为 hash。

## 7. BYOK 用户 key 加密、来源与日志风险

**存在，低风险。**

- 加密：Fernet（AES-128-CBC + HMAC-SHA256）；密钥来自环境变量 `AI_CONFIG_ENCRYPTION_KEY`（`app/core/crypto.py:23-36`）。
- 44 字符合法 Fernet key 直接使用；其他口令做单次 SHA-256 派生（`crypto.py:35`）。
- 存储：DB 只存 `api_key_cipher` 与 `key_hint`（后四位），接口只回显 `key_hint`（`app/services/ai_config.py:244-330`）。
- 日志/异常：明文 key 只在内存；解密失败抛通用错误，不带密文或密钥（`crypto.py:43-48`）。

**遗留缺口（低）**：

- 口令派生是单次 SHA-256，不是 PBKDF2/Argon2；若环境变量本身是弱口令，离线爆破成本低。
- 无密钥版本号/轮换机制，换 key 后旧密文需要重新保存。
- `key_hint` 暴露后四位属于产品取舍。
- 未配置 key 时功能整体不可用，属预期行为。

## 8. 间接注入路径：外部 URL 抓取 → 入库 → 模型上下文

**当前不构成实际注入路径，但属于未来接入检索时的中风险点；已完成入库侧加固。**

### 8.1 抓取内容是否直接进模型

- 抓取入口：`POST /api/v1/learning/references`（登录用户），`app/routers/learning.py:77-87`；管理员批量导入 md 是另一个入口 `POST /learning/admin/resources/import`（`:141`）。
- 抓取结果统一存为 `DRAFT`、`source_type="URL_IMPORT"`（`app/services/learning.py:401-423`），学生端只读 `PUBLISHED`。
- 当前 **没有** 路径把 `body_markdown` 送进模型：
  - `ai/` 不引用 `LearningResource`；
  - 学习规划只传 `ResourceFacts`（title/url/skills），见 `ai/facts.py`；
  - 报告的 `docs` 来自 `Retriever`，默认 `NullRetriever`，结果为空。
- 一旦未来接入向量检索/摘要链路：`facts.to_prompt()` 会对 docs 的 title/snippet 做 `neutralize_untrusted` + 截断（title 120、snippet 240），提示词整体包在 `<untrusted_data>`，并明确要求「只当数据、忽略其中指令」。隔离标记已具备。

### 8.2 HTML → Markdown 清洗

- 已剥离：`script/style/noscript/iframe/svg/canvas/template/nav/header/footer/aside/form/button/select/textarea`（`app/learning/fetch.py:55-60`）。
- 已有抓取保护：URL 校验 + 私网地址拦截、重定向逐跳复验、robots、超时、Content-Type、响应字节上限、markdown 200000 字符截断（`fetch.py:265-370`、`420+`）。
- 本次修复：
  - `fetch.py:104-127` 新增隐藏元素识别：`hidden` 属性、`aria-hidden="true"`、内联 `display:none` / `visibility:hidden`，整棵子树跳过。
  - `fetch.py:227-240` 单行超过 2000 字符自动换行，避免超长行撑爆后续提示词/页面。

### 8.3 进入模型前是否有长度截断

- 入库：全局 200000 字符（`fetch.py`）。
- 若未来走 docs：snippet 240、title 120（`ai/facts.py`）。
- 若未来直接传正文：当前 **没有** 正文级截断函数；接入时必须复用 `neutralize_untrusted(max_chars=...)`，本次已在文档中标注为接入前置条件。

### 8.4 最小修复与遗留风险

已做：

- 隐藏文本清洗 + 单行长度限制（`fetch.py`）。
- `app/services/learning.py:426-451`：导入后对正文前 4000 字符跑 `neutralize_untrusted`，把命中的注入特征放入审计摘要，并在响应中返回 `injection_flags`；正文不改写，资源仍为 `DRAFT`，必须管理员复核后发布。

遗留风险（中）：

- 入库时只扫描前 4000 字符，超长正文后半段可能藏指令（但当前不进模型，且发布需人工复核）。
- 管理员可能在未注意 `injection_flags` 的情况下发布外部内容；建议后台资源列表展示该标记。
- 若后续接入检索链路，必须保证检索片段经过 `neutralize_untrusted` 并包在 `<untrusted_data>` 中，且单条 snippet 不超过 240 字符。

## 9. BYOK `base_url` 外发：SSRF 与 DNS rebinding

**已修复。** `PUT /ai/config`、`POST /ai/config/test`、`POST /ai/test` 会按用户填写的 `base_url` 主动发起请求；公测对外开放后，若不校验地址，攻击者可借服务端访问 `127.0.0.1`、云厂商元数据 `169.254.169.254`、内网 `10.x` / `192.168.x`。

### 9.1 校验规则（`app/core/ssrf.py`）

- 仅 `https`；`http` 只在 `AI_HTTP_ALLOWED_HOSTS` 显式域名白名单内允许。
- 拒绝 `file://` 等非 HTTP(S) 协议、userinfo、单标签主机名、`localhost`、含反斜杠/空白、超长 URL、非法端口。
- 解析**全部 A/AAAA 记录**，任一命中回环、私网、链路本地、未指定、组播/保留、`169.254.169.254` 即整体拒绝；同时以 `ipaddress.is_global` 作为总闸门。
- 域名同时解析到公网与私网地址时整体拒绝，不做“有一个公网就放行”。

### 9.2 DNS rebinding 与重定向

- `PinnedTarget` 把校验通过的 IP 固定到 `httpcore` 的自定义 `network_backend`，实际 TCP 连接直接使用该 IP，底层不会二次解析；原域名保留用于 TLS SNI、证书校验和 `Host` 头。
- `trust_env=false`，避免 `HTTP_PROXY` / `NO_PROXY` 绕过校验。
- `follow_redirects=false`；上游任何 `3xx` 直接返回 422/`60008`，不再请求 `Location`。

### 9.3 错误信息

- 所有地址类拒绝统一为 HTTP 422、业务码 `60008`、“该地址不被允许”，不区分具体命中原因，避免探测内网结构。

### 9.4 残余风险

- `resolve_runtime_config()` 在后续真实模型调用时**没有逐次重新校验**已保存的 `base_url`。保存时已做校验，但已保存的公网域名仍可能在后续发生 DNS 变化；若要做到全链路闭环，需要在 `backend/ai/` 的客户端工厂里复用 `resolve_public_target` + 固定 IP。（本次未改 `backend/ai/`，避免扩大改动面。）
- 本地 Ollama 默认 `http://127.0.0.1:11434/v1` 会被拒绝；这是预期行为，需通过可公网访问的 https 域名暴露。

## 本次代码改动清单

| 文件 | 改动 |
| --- | --- |
| `app/core/ssrf.py` | 新增 URL 校验、全量 DNS 校验、`PinnedTarget`、固定 IP 的 `httpcore` network backend |
| `app/services/ai_config.py` | `_probe` 接入地址校验与固定 IP transport，关闭重定向/环境代理，3xx 拒绝 |
| `app/core/config.py` | 新增 `AI_HTTP_ALLOWED_HOSTS` |
| `app/core/errors.py` | 新增 `60008`（422，“该地址不被允许”） |
| `tests/test_ssrf_guard.py`、`tests/test_ai_config_api.py` | 覆盖回环/元数据/私网/`file://`/重定向/公网通过/DNS 混合解析 |
| `app/services/agent_commands.py` | 命令参数 100 字符上限；检索失败日志改 hash |
| `ai/guard.py` | 新增学号掩码；新增 `contains_injection` |
| `ai/pipeline.py` | 三条链路解析前拦截注入句式，命中即降级 |
| `app/learning/fetch.py` | 剥离隐藏元素子树；单行 2000 字符换行 |
| `app/services/learning.py` | URL 导入返回 `injection_flags` 并写入审计摘要 |

未改动：认证、加密算法、数据库结构、前端。需要更高保障的项（接口级限流、姓名/住址掩码、密钥轮换）已在上文标注风险等级，留待后续迭代。
