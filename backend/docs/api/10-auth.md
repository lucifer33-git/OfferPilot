# 10 · 登录注册接口契约（本轮实施范围）

> 契约版本：**v0.2（auth only）** · 2026-11-01 · 产出者：backend-ai
> 实现状态：**🟢 已实现（2026-11-02）** · 代码 `app/routers/auth.py`、`app/services/auth.py`、`app/core/security.py` · 测试 `tests/test_auth.py`（18 例全绿）
> 依赖：[00-conventions.md](./00-conventions.md) 的信封、错误码、限流、校验规则。
> **本轮只实现 5 个接口**：发送验证码、注册、登录、刷新令牌、退出登录。其余接口（资料、岗位、报告、简历、学习、社区、管理端）在 `01-user-api.md` / `02-admin-api.md` 中仍是草案，**未进入实施**。

## 0 与全量草案（01）的差异

| 项 | 01 草案 | 本契约（v0.2） | 原因 |
|---|---|---|---|
| 登录 | `login_type` + `account`（手机/邮箱）+ 验证码登录 | **`phone` + `password`**，无 `login_type`；v0.3 起增加 **可选 `student_id`**（与 `phone` 二选一） | 邮箱注册未冻结（D1），验证码登录属 P2，先砍掉减少状态 |
| 验证码场景 | `REGISTER`/`LOGIN`/`RESET_PASSWORD` | **仅 `REGISTER`**，其他值返回 422 并提示「该场景未开放」 | 忘记密码本轮不做 |
| 刷新令牌复用 | 复用即全端下线 | 复用即全端下线，但**新增 5 秒幂等窗口** | 并发刷新/网络重试会误杀正常用户 |
| 令牌声明 | 未定义类型标识 | 新增 `typ`：`access` / `refresh` | 防止 refresh 被当 access 使用 |
| 退出登录 | 需携带 Bearer | Bearer **可选**，仅凭 refresh 也能登出 | access 过期时用户仍须能登出 |

## 1 数据模型

### 1.1 AuthUser（注册/登录返回的用户对象）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | UUID v7，后续所有接口的 `sub` |
| `phone` | string \| null | **脱敏** `138****1234`；学号注册用户没有手机号 → `null` |
| `student_id` | string \| null | v0.3：**脱敏** `20******56`（保留前后各 2 位）；短信注册用户为 `null` |
| `entitlement_type` | string | 额度类型：`FREE` / `SUFE_FREE` 等 |
| `quota_remaining` | int \| null | 共享额度池真实余额；`null` 表示不限额度（演示账号） |
| `resume_quota_mode` | string | **简历生成**额度展示口径：`UNLIMITED` / `FREE_WINDOW` / `QUOTA`；`FREE_WINDOW` 时前端不要显示「已消耗 N 次」 |
| `resume_free` | object | 新人简历免费窗口：`{active: bool, ends_at: string\|null, window_days: int}`；口径见 `20-resume.md` 第 7 节 |
| `nickname` | string | 2–20 字符；注册未填时为「同学_」+ 手机号/学号后 4 位 |
| `avatar_url` | string \| null | 本轮恒为 null（头像功能未实施） |
| `status` | string | `ACTIVE` / `DISABLED` / `DEACTIVATED` |
| `created_at` | string | RFC 3339，如 `2026-11-01T17:30:00+08:00` |

### 1.2 TokenPair

| 字段 | 类型 | 说明 |
|---|---|---|
| `access_token` | string | JWT，30 分钟有效 |
| `refresh_token` | string | 不透明字符串（JWT 格式但对客户端不透明），7 天有效 |
| `token_type` | string | 固定 `Bearer` |
| `expires_in` | int | access 剩余秒数，固定 `1800` |

### 1.3 JWT 声明（服务端内部约定，客户端**不得**解析）

```json
{
  "sub": "0193f0c2-8f4e-7c1a-9b2d-3e5f6a7b8c9d",
  "aud": "user",
  "iss": "job-assistant",
  "typ": "access",
  "jti": "6b1f9c2e-...",
  "iat": 1761980000,
  "exp": 1761981800
}
```

- 算法：HS256，密钥 ≥ 32 字节，从环境变量 `JWT_SECRET` 读取（禁止入库、禁止进代码）。
- `typ=refresh` 的令牌**不得**用于业务接口：收到 refresh 当 access 用 → `401 / 20002`（令牌无效，不区分原因，防探测）。
- 前端只把 JWT 当作「是否已登录」的布尔依据，**不得**解出 `sub` 做本地鉴权判断。

## 2 接口总览

| # | 方法 | 路径 | 鉴权 | 说明 |
|---|---|---|---|---|
| 1 | POST | `/api/v1/auth/verification-codes` | 无 | 发送注册短信验证码 |
| 2 | POST | `/api/v1/auth/register` | 无 | 注册（成功即登录）：短信通道或学号直注（v0.3） |
| 3 | POST | `/api/v1/auth/login` | 无 | `phone` 或 `student_id` + 密码登录 |
| 4 | POST | `/api/v1/auth/refresh` | 无（凭 refresh） | 刷新令牌（轮换） |
| 5 | POST | `/api/v1/auth/logout` | Bearer（可选） | 退出登录 |
| 6 | GET | `/api/v1/auth/registration-status` | 无 | 公测名额状态（公开只读，见 §18） |

统一请求头：`Content-Type: application/json`、`Accept: application/json`；建议客户端附带 `X-Request-Id`（便于排障）。本节接口**不需要** `Idempotency-Key`。

---

## 3 发送注册验证码

```
POST /api/v1/auth/verification-codes
```

- **鉴权**：无
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `phone` | string | 是 | 11 位大陆手机号，`^1[3-9]\d{9}$` |
| `scene` | string | 是 | 本轮仅 `REGISTER`；其他值 → 422 |

- **成功 `200`**

```json
{
  "code": 0,
  "message": "ok",
  "data": { "expires_in": 300, "cooldown_seconds": 60, "debug_code": null },
  "request_id": "0193f0c2-...",
  "server_time": "2026-11-01T17:30:00+08:00"
}
```

| 字段 | 说明 |
|---|---|
| `expires_in` | 验证码有效期 300 秒 |
| `cooldown_seconds` | 同一手机号下次可发送的间隔 60 秒 |
| `debug_code` | **仅 `APP_ENV=local` 时返回验证码明文**，其余环境恒为 `null`；前端不得展示 |

- **业务规则**
  1. 6 位数字，5 分钟有效，**单次使用**（校验成功即作废）。
  2. 同一手机号 60 秒 1 条、每日 5 条；同一 IP 每小时 10 条。
  3. 同一验证码连续输错 5 次即作废，需重新发送。
  4. 已注册手机号**同样返回 200**（避免被用来枚举用户）；是否已注册在注册接口才暴露。
  5. 服务端只存验证码哈希，不存明文；日志中验证码一律脱敏。

- **错误**

| HTTP | code | message | 场景 |
|---|---|---|---|
| 422 | 10001 | 参数校验失败 | 手机号格式错误 / 场景未开放 |
| 429 | 10004 | 请求过于频繁，请稍后重试 | 60 秒冷却内、当日 5 条用完、IP 超限 |
| 503 | 100004 | 依赖服务不可用 | 短信服务商故障（`Retry-After` 30） |

---

## 4 注册

```
POST /api/v1/auth/register
```

- **鉴权**：无
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `phone` | string | 是 | 11 位，`^1[3-9]\d{9}$` |
| `code` | string | 是 | 6 位数字验证码 |
| `password` | string | 是 | 8–64 位，**必须同时含字母与数字**，不得与手机号相同 |
| `nickname` | string | 否 | 2–20 字符；不填则「同学_」+ 手机号后 4 位 |
| `invite_code` | string | **是** | 公测邀请码，≤64；大小写不敏感且**决定学校**；不存在 `30012`、停用 `30013`、本校满额 `30014` |
| `agree_terms` | bool | 是 | 必须为 `true`，否则 422（协议版本后续在用户表记录） |

- **成功 `201`**，响应头 `Location: /api/v1/users/me`

```json
{
  "code": 0,
  "message": "created",
  "data": {
    "user": {
      "id": "0193f0c2-8f4e-7c1a-9b2d-3e5f6a7b8c9d",
      "phone": "138****1234",
      "nickname": "同学_1234",
      "avatar_url": null,
      "status": "ACTIVE",
      "role": "USER",
      "school_code": "SUFE",
      "created_at": "2026-11-01T17:30:00+08:00"
    },
    "tokens": {
      "access_token": "eyJhbGciOiJIUzI1NiIs...",
      "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
      "token_type": "Bearer",
      "expires_in": 1800
    }
  },
  "request_id": "0193f0c2-...",
  "server_time": "2026-11-01T17:30:00+08:00"
}
```

- **业务规则**
  1. 注册成功**即登录**，直接下发 TokenPair，前端无需再调登录。
  2. 验证码校验通过后立即作废；注册失败（如手机号已存在）不回滚验证码消耗，需重新获取——防止用错误请求反复试探验证码。
  3. 手机号已注册 → `409 / 30001`（此处必须明确告知，否则用户无法理解失败原因；这是有意的存在性暴露）。
  4. 密码以 **Argon2id** 哈希存储（memory 64 MB、iterations 3、parallelism 4），任何响应与日志不得出现明文或哈希。

- **错误**

| HTTP | code | message | 场景 |
|---|---|---|---|
| 409 | 30001 | 手机号或邮箱已被注册 | 手机号已存在 |
| 422 | 20007 | 验证码错误或已过期 | 验证码不匹配 / 超 5 分钟 / 已使用 / 错误 5 次 |
| 422 | 30004 | 密码不符合安全策略 | 长度不足、缺字母或数字、与手机号相同、命中弱口令 |
| 422 | 10001 | 参数校验失败 | 手机号格式、`agree_terms=false`、未知字段 |
| 429 | 10004 | 请求过于频繁，请稍后重试 | 同 IP 注册频率超限（3 次/小时） |
| 403 | 30010 | 公测注册暂未开放 | `REGISTRATION_OPEN=false`（验证码发送同样拒绝） |
| 409 | 30011 | 公测名额已满 | 累计注册数达到 `BETA_SEAT_LIMIT`（总量） |
| 403 | 30012 | 邀请码无效或已停用 | 邀请码未填写或不存在 |
| 403 | 30013 | 邀请码已停用 | 命中 `BETA_INVITE_CODES_DISABLED` |
| 409 | 30014 | 本校公测名额已满 | 邀请码所属学校达到 `SCHOOL_SEAT_LIMITS` 上限 |
| 422 | 30007 | 学号格式不正确 | 学号不符合邀请码所属学校的规则（跨校组合） |

---

## 5 登录

```
POST /api/v1/auth/login
```

- **鉴权**：无
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `phone` | string | 是 | 已注册手机号，`^1[3-9]\d{9}$` |
| `password` | string | 是 | 8–64 位 |

- **成功 `200`**：`data.user`（AuthUser）+ `data.tokens`（TokenPair），结构同 §4

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "user": { "id": "0193...", "phone": "138****1234", "nickname": "同学_1234", "avatar_url": null, "status": "ACTIVE", "role": "USER", "school_code": "SUFE", "created_at": "2026-11-01T17:30:00+08:00" },
    "tokens": { "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "Bearer", "expires_in": 1800 }
  },
  "request_id": "0193f0c2-...",
  "server_time": "2026-11-01T17:30:00+08:00"
}
```

- **业务规则**
  1. **账号不存在与密码错误返回完全相同的响应**：`401 / 20005`，message 固定「手机号或密码错误」。用户不存在时同样执行一次 Argon2 校验（dummy hash），避免响应时间差泄露账号存在性。
  2. 账号被禁用 → `403 / 20006`「账号已被禁用」，可在登录阶段暴露（否则用户会持续重试）。
  3. 已注销（`DEACTIVATED`）且在 30 天冷静期内 → 登录成功并自动恢复为 `ACTIVE`；超过 30 天 → `401 / 20005`（账号已物理删除）。
  4. 登录失败计数：同一来源（IP）对同一账号连续失败 10 次锁定 15 分钟；同 IP 5 次/分钟。
     计数键为 `账号 + 来源 IP`，避免攻击者仅凭手机号反复连错就把受害者锁在门外。
  5. 每次登录签发**新的**会话记录（refresh 的 `jti` 入库），不挤掉其他设备的会话。

- **错误**

| HTTP | code | message | 场景 |
|---|---|---|---|
| 401 | 20005 | 账号或密码错误 | 账号不存在或密码错误（文案一致） |
| 403 | 20006 | 账号已被禁用 | `status=DISABLED` |
| 422 | 10001 | 参数校验失败 | 手机号格式错误、密码长度不合法、未知字段 |
| 429 | 20010 | 认证尝试次数过多，账号已临时锁定 | 同来源（IP）对同账号 10 次失败 / 同 IP 5 次每分钟 |

---

## 6 刷新令牌

```
POST /api/v1/auth/refresh
```

- **鉴权**：无（凭 `refresh_token`）
- **请求头**：`Content-Type: application/json`
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `refresh_token` | string | 是 | 登录/注册下发的刷新令牌 |

- **成功 `200`**

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "access_token": "eyJ...",
    "refresh_token": "eyJ...",
    "token_type": "Bearer",
    "expires_in": 1800
  },
  "request_id": "0193f0c2-...",
  "server_time": "2026-11-01T17:30:00+08:00"
}
```

- **轮换规则（必须实现，否则令牌可被无限重放）**
  1. 每次刷新签发**新的** refresh_token，旧的在服务端标记为已使用。
  2. **5 秒幂等窗口**：同一旧 refresh 在 5 秒内被重复提交（前端并发刷新、网络重试），返回**同一组**新令牌，不判为攻击。
  3. 超过 5 秒再次使用已轮换的旧令牌：
     - 若后继令牌**已被实际使用**（已再次轮换）或已撤销 → 判定为令牌泄露，**撤销该用户全部会话**，返回 `401 / 20004`，前端必须跳转登录页；
     - 若后继令牌**从未被使用**（响应超时/丢失后客户端重试）→ 按幂等重试处理，返回**同一组**后继令牌，不撤销会话。
  4. 刷新时校验用户状态：已禁用 → `403 / 20006`；已注销 → `401 / 20004`。
  5. **并发原子性**：轮换使用 `UPDATE ... WHERE rotated_at IS NULL` 条件更新，只有一个并发请求能抢占；
     竞争失败者回滚后按 5 秒宽限期复用胜者的同一组令牌。`user_sessions.replaced_by` 另有唯一索引兜底，
     保证一个旧会话最多接续一条后继链。迁 MySQL 后语义不变（无需行锁）。

- **错误**

| HTTP | code | message | 场景 |
|---|---|---|---|
| 401 | 20004 | 刷新令牌无效或已被撤销 | 过期、已登出、已轮换后复用 |
| 401 | 20002 | 令牌无效 | 结构损坏 / `typ` 不是 `refresh` |
| 403 | 20006 | 账号已被禁用 | 用户状态为 `DISABLED` |
| 422 | 10001 | 参数校验失败 | 缺失 `refresh_token` |

---

## 7 退出登录

```
POST /api/v1/auth/logout
```

- **鉴权**：`Authorization` **可选**
  - 登出按**会话**撤销：会话一旦撤销，其 refresh 与 access 同时失效（access 与会话通过 `access_jti` 绑定，无需独立黑名单表）。
  - 携带有效 Bearer：额外校验并撤销该 access 所属会话；未携带或已过期也照常撤销 refresh 所属会话，仍返回 200（用户必须能登出）。
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `refresh_token` | string | 是 | 当前会话的刷新令牌 |
| `logout_all` | bool | 否 | `true` 时吊销该用户全部会话，默认 `false` |

- **成功 `200`**

```json
{
  "code": 0,
  "message": "ok",
  "data": { "revoked_count": 1 },
  "request_id": "0193f0c2-...",
  "server_time": "..."
}
```

- **业务规则**：幂等——对已撤销的 refresh 再次登出，返回 `200` 且 `revoked_count = 0`，不报错。
- **错误**：`422/10001` 缺失 `refresh_token`。**不存在** 401 场景（登出不应因令牌过期而失败）。

---

## 8 限流与防刷（本节接口）

| 接口 | 维度 | 限制 |
|---|---|---|
| `verification-codes` | 手机号 | 60 秒 1 条、5 条/天 |
| `verification-codes` | IP | 10 条/小时 |
| `register` | IP | 3 次/小时 |
| `login` | IP | 5 次/分钟 |
| `login` | 来源 IP + 账号 | 连续失败 10 次 → 锁 15 分钟（`20010`），只锁该来源 |
| `refresh` | 用户 | 30 次/小时 |
| `logout` | 用户 | 30 次/小时 |
| `registration-status` | IP | 60 次/分钟（独立限额，只防高频刷，不与注册/登录限额互相占用） |

超限响应附 `Retry-After`（秒）。

**实现说明（2026-11-06）**：限流与锁定仍是**进程内**实现（默认，不引入额外运行时依赖）。
为避免内存无界增长，键表设有数量上限（`RATE_LIMIT_MAX_KEYS`，默认 20000）并按
`RATE_LIMIT_SWEEP_INTERVAL_SECONDS`（默认 60 秒）定期淘汰过期键。多 worker / 多副本部署时
限额会按进程数放大，应用启动时会检测 `WEB_CONCURRENCY` / `UVICORN_WORKERS` / `GUNICORN_WORKERS`，
**大于 1 直接拒绝启动**并输出可读原因；此场景应改用 Redis 共享计数或网关层限流。

## 9 安全要求（实现方必须满足）

1. HTTPS 强制；本地除外。
2. 密码 Argon2id；验证码只存哈希；两者都比较时使用常数时间比较。
3. 登录失败文案统一，用户不存在时执行 dummy 校验，防时序侧信道。
4. 令牌不进 URL、不进日志、不进前端埋点；日志中手机号脱敏为 `138****1234`。
5. 注册与登录接口禁止被 CDN/代理缓存（`Cache-Control: no-store`）。
6. 响应头附 `X-Content-Type-Options: nosniff`（全局中间件负责）。
7. 前端存储建议：access 存**内存**；refresh 优先 `httpOnly + Secure + SameSite=Lax` Cookie。本契约因需兼容小程序/多端，采用 JSON 返回，Web 端若落 `localStorage`，必须配合严格 CSP 并对 XSS 做审计——这是已知风险，不是「可选项」。

## 10 前端对接流程

```
首次进入
  ├─ 有 refresh_token → POST /auth/refresh
  │     ├─ 200 → 写入 access，进入首页
  │     └─ 401/20004 → 清除本地令牌，跳登录页
  └─ 无 → 登录/注册页

注册
  1. POST /auth/verification-codes  {phone, scene: "REGISTER"}
  2. 60 秒倒计时（用返回的 cooldown_seconds）
  3. POST /auth/register  → 201，直接拿 tokens，无需再登录

登录
  POST /auth/login → 200，写入 tokens

运行期 401
  → 单飞刷新（同一时刻只发一次 /auth/refresh，其余请求排队）
  → 刷新成功：重放原请求，最多 1 次
  → 刷新失败：清空状态 → 登录页
```

**必须注意**：多个请求同时 401 时只允许发一次 refresh，否则会触发轮换复用检测导致全端下线。

## 11 幂等与并发说明

- 注册：不做幂等键；重复提交同一手机号由唯一约束兜底，第二次返回 `409/30001`。
- 登录：天然幂等（每次签发新会话，旧会话不失效）。
- 刷新：见 §6 的 5 秒幂等窗口；轮换由条件更新 + `replaced_by` 唯一索引保证并发安全。
- 登出：幂等，重复调用返回 `revoked_count: 0`。

## 12 验收用例（交给 testAG）

| ID | 场景 | 步骤 | 预期 |
|---|---|---|---|
| AUTH-01 | 注册成功 | 取码 → 注册（合规密码） | 201，返回 user + tokens，`phone` 脱敏 |
| AUTH-02 | 注册重复手机号 | 同手机号再注册 | 409 / 30001 |
| AUTH-03 | 验证码错误 | 注册时传错误验证码 | 422 / 20007 |
| AUTH-04 | 验证码复用 | 用已成功的验证码再注册另一手机号 | 422 / 20007 |
| AUTH-05 | 弱密码 | `12345678` / `abcdefgh` / 与手机号相同 | 422 / 30004 |
| AUTH-06 | 未同意协议 | `agree_terms=false` | 422 / 10001 |
| AUTH-07 | 登录成功 | 正确手机号 + 密码 | 200，tokens 完整 |
| AUTH-08 | 密码错误 | 错误密码 | 401 / 20005，文案与「账号不存在」完全一致 |
| AUTH-09 | 账号不存在 | 未注册手机号 | 401 / 20005，响应体与 AUTH-08 相同 |
| AUTH-10 | 账号禁用 | 管理端置 DISABLED 后登录 | 403 / 20006 |
| AUTH-11 | 连续失败锁定 | 连续 10 次错误密码 | 第 10 次后 429 / 20010 |
| AUTH-12 | 刷新成功 | 用 refresh 换新令牌 | 200，新 refresh ≠ 旧 refresh |
| AUTH-13 | 旧令牌复用（后继令牌已使用） | 用旧 refresh 再刷新（>5 秒，且后继令牌已被使用） | 401 / 20004，且该用户全部会话失效 |
| AUTH-13b | 旧令牌重试（后继令牌未使用） | 用旧 refresh 重试（>5 秒，后继令牌从未被使用） | 200，返回**同一组**后继令牌，不撤销会话 |
| AUTH-14 | 并发刷新 | 5 秒内用同一 refresh 并发 3 次 | 3 次均 200，返回**同一组**新令牌 |
| AUTH-15 | access 当 refresh | 用 access_token 调 refresh | 401 / 20002 |
| AUTH-16 | 登出 | 携 Bearer + refresh 登出 | 200，`revoked_count=1`，旧 refresh 立即失效 |
| AUTH-17 | 登出幂等 | 重复登出同一 refresh | 200，`revoked_count=0` |
| AUTH-18 | 验证码冷却 | 60 秒内二次发送 | 429 / 10004 |
| AUTH-19 | 手机号枚举 | 对未注册手机号请求验证码 | 200（与已注册完全一致） |
| AUTH-20 | 字段严格性 | 请求体多传 `email` 字段 | 422 / 10001（未知字段拒绝） |

## 13 实现前置依赖（非本契约内容，供排期参考）

| 依赖 | 用途 |
|---|---|
| `users` 表 | id / phone(唯一) / student_id(唯一) / password_hash / nickname / status / created_at / updated_at；`student_id` 唯一性由数据库唯一索引 `ix_users_student_id` 兜底（迁移 0010） |
| `user_sessions` 表 | jti / refresh_token_hash / user_id / created_at / expires_at / revoked_at / rotated_at / replaced_by |
| 验证码存储 | Redis 或表：phone + scene + code_hash + attempts + expires_at |
| 短信服务商 | 阿里云/腾讯云短信，需在 `app/core/config.py` 注入凭据（不进代码） |

## 14 待确认

| # | 问题 | 当前取向 |
|---|---|---|
| Q1 | 是否需要邮箱注册/找回密码 | 本轮不做，字段与接口均不预留 |
| Q2 | 注册是否强制勾选《用户协议》《隐私政策》版本号 | 只校验 `agree_terms=true`，不记录版本 |
| Q3 | 是否支持注销后 30 天内自动恢复 | 已写入规则（§5 规则 3），需产品确认 |
| Q4 | 短信服务商选择 | 未定，影响 `503/100004` 的表现 |

## 15 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v0.2 | 2026-11-01 | 从 01 草案中抽出登录注册 5 个接口，收敛为可实施版本；新增 5 秒刷新幂等窗口、`typ` 声明、20 条验收用例 |
| v0.4 | 2026-11-06 | 安全修复：限流器有界化 + 多 worker 告警（H2）、登录锁定改为来源 IP + 账号（M5）、刷新轮换条件更新 + `replaced_by` 唯一索引（M7） |
| v0.5 | 2026-11-06 | 学号规则收紧：4 位年份（2018–2035）+ 6 位编号，共 10 位 ASCII 数字；并发重复注册由数据库唯一索引兜底，失败方返回 `409/30008` |
| v0.6 | 2026-11-06 | 新增公开只读接口 `GET /auth/registration-status`：注册开关、名额上限、已注册人数、剩余名额、是否需邀请码 |

## 16 实现状态与已知偏差（2026-11-02）

实现文件：`app/routers/auth.py`（路由）、`app/services/auth.py`（注册/登录/刷新/登出）、`app/services/verification.py`（验证码）、`app/core/{config,errors,security,rate_limit}.py`、`app/models/*`、`app/db/*`、`tests/test_auth.py`。

已实现与契约一致的部分：

- 5 个接口全部落地，状态码与业务码符合 §3–§7。
- 注册即登录；手机号脱敏；未知字段拒绝；`agree_terms` 强制。
- 登录失败文案统一 + dummy Argon2 校验（防时序枚举）；连续 10 次失败锁定 15 分钟。
- 刷新令牌轮换、5 秒幂等窗口、超窗复用触发全端下线。
- 登出幂等（重复登出返回 `revoked_count: 0`）。

已知偏差（有意为之，后续迭代处理）：

| # | 偏差 | 原因 / 影响 |
|---|---|---|
| 1 | ~~登出不吊销 access 令牌~~ **已在 2026-11-03 修复** | access 与会话绑定（`user_sessions.access_jti`），登出 / 撤销会话后立即失效，无需独立黑名单表；受保护接口上线时一并完成 |
| 2 | 限流为**进程内内存**实现（**2026-11-06 已加有界键表 + TTL 淘汰 + 多 worker 启动告警**） | 单实例可用；多实例部署时限额仍会按实例数放大，需迁 Redis 或网关限流 |
| 3 | 验证码无真实短信网关 | `APP_ENV=local` 时通过 `debug_code` 回显；生产需接服务商并把 `SMS_DEBUG_MODE=false` |
| 4 | 建表用 `metadata.create_all` | 尚未接 Alembic；多人协作前必须改为迁移脚本（`alembic` 已在依赖中） |
| 5 | `users` 表仅含认证所需字段 | 专业/项目/技能等资料字段留给资料模块迭代 |
| 6 | 登录锁定计数为进程内（**2026-11-06 已改为 IP + 账号组合键**） | 与 #2 同源；重启后计数清零；锁定只作用于同一来源，不再可被定向锁死受害者 |

## 17 公测学号直注通道（v0.3，2026-11-05）

> 目的：公测期间上财学生凭学号直接注册，绕过短信服务商。**短信通道保留不动**。

### 17.1 开关（默认 fail-closed）

| 环境变量 | 默认 | 含义 |
|---|---|---|
| `REGISTRATION_OPEN` | `true` | 注册总开关；`false` 时验证码发送与注册一律 `403 / 30010` |
| `BETA_SEAT_LIMIT` | `2000` | 累计注册总名额（默认 2000 = 上财 1000 + 北邮 500 + 武汉理工 500）；`0` 表示不限，满额 `409 / 30011` |
| `SCHOOL_CODES` | `SUFE,BUPT,WHUT` | 学校代码集合；注册必须能由邀请码归属到其中一所 |
| `DEFAULT_SCHOOL_CODE` | `SUFE` | 无学校前缀的历史邀请码归属学校（与存量账号一致） |
| `SCHOOL_NAMES` | JSON | 学校名称，如 `{"SUFE": "上海财经大学", ...}` |
| `SCHOOL_STUDENT_ID_PATTERNS` | JSON | 分学校学号正则；SUFE/BUPT 为 4 位年份 + 6 位编号，WHUT 为 `10` + 两位年份 + 6 位编号 |
| `SCHOOL_SEAT_LIMITS` | JSON | 分学校名额，默认 `{"SUFE": 1000, "BUPT": 500, "WHUT": 500}`；单校满额 `409 / 30014`，可单独覆盖某校 |
| `SCHOOL_INVITE_PREFIXES` | JSON | 邀请码前缀，默认 `sufe / bupt / whut`（大小写不敏感） |
| `BETA_INVITE_CODES` | 空 | 邀请码，逗号分隔、大小写不敏感；为空时一律 `403 / 30012`（fail-closed） |
| `BETA_INVITE_CODES_DISABLED` | 空 | 临时停用的邀请码，逗号分隔；命中返回 `403 / 30013`，停用项保留在主配置中便于随时恢复 |
| `REGISTRATION_MODE` | `sms` | `sms` / `student_id` / `both`；默认只开短信 |
| `STUDENT_ID_PATTERN` | `^20(?:1[8-9]\|2[0-9]\|3[0-5])[0-9]{6}$` | 兼容保留的默认规则；实际校验使用 `SCHOOL_STUDENT_ID_PATTERNS` 中邀请码所属学校的规则 |
| `STUDENT_ID_WHITELIST_FILE` | 空 | 可选白名单文件，每行一个学号；配置后仅白名单内可注册 |
| `STUDENT_ID_PUBLIC_BETA` | `false` | 生产环境必须显式 `true` 才开放学号直注 |
| `STUDENT_ID_ENTITLEMENT_TYPE` | `SUFE_FREE` | 学号用户额度类型 |
| `STUDENT_ID_DEFAULT_QUOTA_REMAINING` | `20` | 学号用户初始额度 |
| `STUDENT_ID_IP_LIMIT_PER_HOUR` | `5` | 按 IP 限流 |
| `STUDENT_ID_ATTEMPT_LIMIT_PER_HOUR` | `3` | 按学号哈希限流 |

生效规则：`REGISTRATION_MODE` 包含 `student_id`，且（`APP_ENV != production` 或
`STUDENT_ID_PUBLIC_BETA=true`）。不满足 → `403 / 30006「当前注册方式未开放」`。
生产漏配时为**关闭**而不是全开放。

### 17.2 学校归属与学号规则（v0.7，2026-11-08）

**学校只由邀请码决定，不由学号猜测**（SUFE 与 BUPT 的学号规则完全相同）：

| 学校 | 邀请码前缀 | 学号规则 | 示例 |
|---|---|---|---|
| `SUFE` | `sufe` | `^20(?:1[8-9]\|2[0-9]\|3[0-5])[0-9]{6}$` | `2025111191` |
| `BUPT` | `bupt` | 同上 | `2026111902` |
| `WHUT` | `whut` | `^10(?:1[8-9]\|2[0-9]\|3[0-5])[0-9]{6}$`（10 位） | `1026190301` |

规则：
1. 邀请码去掉空格、转小写后匹配 `BETA_INVITE_CODES`；命中 `BETA_INVITE_CODES_DISABLED` 返回 `30013`，
   不存在返回 `30012`。
2. 邀请码以某校前缀开头即归属该校；无前缀的历史通用码归 `DEFAULT_SCHOOL_CODE`（默认 SUFE）。
3. 学号按**归属学校**的规则校验；跨校组合（北邮邀请码 + 武汉理工学号）一律 `422 / 30007`。
4. 名额先判总量（`30011`），再判分校（`30014`）；单校满额不影响其它学校。
5. `users.school_code` 在注册时写入，登录响应与 `/users/me` 均返回该字段。

### 17.3 注册请求

`POST /api/v1/auth/register`（无需登录）：

```json
{
  "method": "student_id",
  "student_id": "2023110456",
  "password": "Passw0rd!",
  "nickname": "上财同学",
  "invite_code": "offerpilot-beta-2026",
  "agree_terms": true
}
```

- `method` 默认 `sms`，短信注册仍为 `phone + code`。
- `invite_code` 对两种注册方式都**必填**，缺失/无效/停用统一 `403 / 30012`。
- 学号注册**不接受** `phone` / `code` 字段（422）。
- 密码策略沿用 `validate_password_policy`（≥8 位、字母+数字、不等于账号、非弱口令）。
- 成功 `201`，返回结构与短信注册一致（`data.user` + `data.tokens`）。
- 学号用户 `phone = null`，`student_id` 脱敏为 `20******56`。

### 17.3 登录

`POST /api/v1/auth/login`：`phone` 与 `student_id` **二选一**，仍需 `password`。

### 17.4 错误码

| HTTP | code | 含义 |
|---|---|---|
| 422 | 30007 | 学号格式不正确 |
| 403 | 30006 | 当前注册方式未开放 |
| 409 | 30008 | 注册失败，请核对信息或直接登录（重复注册与白名单未命中**同码同文案**） |
| 503 | 30009 | 学号注册通道不可用（白名单文件读取失败等） |
| 403 | 30010 | 公测注册暂未开放（`REGISTRATION_OPEN=false`） |
| 409 | 30011 | 公测名额已满（累计注册数达到 `BETA_SEAT_LIMIT`） |
| 403 | 30012 | 邀请码无效或已停用（未填写/不存在/被停用） |
| 429 | 10004 | 触发限流，带 `Retry-After` |

### 17.5 安全

- 注册与登录限流：按 IP + 按 `sha256(student_id)` 前 16 位，内存实现（多实例需 Redis）。
- 学号属 PII：响应只返回脱敏值；错误响应不回显完整学号；登录锁定键只用哈希。
- 不提供「学号是否已注册」查询接口，避免枚举；重复注册与白名单未命中统一返回 `30008`。

### 17.6 公测结束如何关闭

1. `REGISTRATION_MODE` 改为 `sms`（或删除该配置，默认即 `sms`）；
2. 如已上线生产，保持 `STUDENT_ID_PUBLIC_BETA=false`；
3. 已注册的学号用户不受影响，可继续用学号登录；无需数据迁移；
4. 如需彻底停用学号登录，再单独评估（当前未提供该开关）。

## 18 公测名额状态（v0.6，2026-11-06）

> 目的：注册页展示「是否开放 / 还剩多少名额 / 是否需要邀请码」。
> **无需登录**、只读、只返回聚合数字，不暴露任何用户信息。

```
GET /api/v1/auth/registration-status
```

- **鉴权**：无（不需要 Bearer）
- **请求参数**：无
- **成功 `200`**

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "registration_open": true,
    "seat_limit": 2000,
    "registered_users": 12,
    "seats_remaining": 1988,
    "invite_code_required": true,
    "default_school_code": "SUFE",
    "schools": [
      {
        "school_code": "SUFE",
        "school_name": "上海财经大学",
        "seat_limit": 1000,
        "registered_users": 10,
        "seats_remaining": 990,
        "invite_code_prefix": "sufe"
      },
      {
        "school_code": "BUPT",
        "school_name": "北京邮电大学",
        "seat_limit": 500,
        "registered_users": 2,
        "seats_remaining": 498,
        "invite_code_prefix": "bupt"
      },
      {
        "school_code": "WHUT",
        "school_name": "武汉理工大学",
        "seat_limit": 500,
        "registered_users": 0,
        "seats_remaining": 500,
        "invite_code_prefix": "whut"
      }
    ]
  },
  "request_id": "req-...",
  "server_time": "2026-11-06T21:00:00+08:00"
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `registration_open` | bool | 对应 `REGISTRATION_OPEN`；`false` 时注册与验证码发送均返回 `403/30010` |
| `seat_limit` | int | 对应 `BETA_SEAT_LIMIT`；`0` 表示不限量 |
| `registered_users` | int | 累计注册账号数（与注册闸门同一口径） |
| `seats_remaining` | int \| null | 总量剩余：`max(seat_limit - registered_users, 0)`，不会出现负数；`seat_limit=0` 时为 `null` |
| `invite_code_required` | bool | 当前公测闸门恒为 `true`（邀请码必填） |
| `default_school_code` | string | 无学校前缀的历史邀请码归属学校 |
| `schools` | array | 分学校名额；每项含 `school_code`、`school_name`、`seat_limit`、`registered_users`、`seats_remaining`、`invite_code_prefix` |

> 前端用登录 / `/users/me` 返回的 `school_code` 在 `schools` 中找到本校，展示「本校剩余名额」。

- **限流**：按 IP 60 次/分钟（`REGISTRATION_STATUS_IP_LIMIT_PER_MINUTE`），超限 `429/10004` 并附
  `Retry-After`。该限额独立，不占用注册 / 登录 / 验证码的配额。
- **不泄露**：响应只含上述聚合字段与学校名额，不含用户 ID、手机号、学号等任何明细。
- **注册已关闭 / 名额已满**：该接口仍返回 `200`（前端据此展示关闭或满额文案），
  真正的拦截发生在注册接口（`30010` / `30011`）。

