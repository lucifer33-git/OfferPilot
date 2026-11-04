# 后端高危项加固补丁说明

> 面向对象：后续执行合并/上线的人。
> 交付形式：仅补丁 + 本文档，**未改动当前工作区源码**，未提交、未推送远端。

## 1. 交付物清单

| 序号 | 补丁文件 | 对应问题 | 涉及文件 |
|---|---|---|---|
| 01 | `patches/01-config-fail-closed.patch` | 高危 1：默认配置可降级为"无鉴权" | `backend/app/core/config.py`、`backend/.env.example`、`backend/tests/conftest.py` |
| 02 | `patches/02-trusted-proxy-client-ip.patch` | 高危 3：反代下 IP 限流误伤/伪造 | `backend/app/core/config.py`、`backend/app/utils/net.py`（新增）、`backend/app/routers/auth.py`、`backend/.env.example`、`backend/tests/test_client_ip.py`（新增） |
| 03 | `patches/03-verification-code-transaction.patch` | 高危 4：验证码在业务校验前被消费 | `backend/app/services/auth.py`、`backend/app/services/verification.py`、`backend/tests/test_auth.py` |
| 04 | `patches/04-cors-whitelist.patch` | 前端跨域不可达（CORS 未注册） | `backend/app/core/config.py`、`backend/app/main.py`、`backend/.env.example`、`backend/tests/conftest.py`、`backend/tests/test_cors.py`（新增） |

补丁基于当前 HEAD `0a445d6` 生成，路径前缀为仓库根（`a/backend/...`）。

## 2. 应用顺序与依赖

**必须按 01 → 02 → 03 → 04 顺序应用**：

- `02`、`04` 的 `config.py` / `.env.example` 片段以 `01` 修改后的上下文为基准；
- `04` 的 `config.py` 片段位于 `02` 新增的可信代理配置之后，`04` 的 `conftest.py` 片段位于 `01` 新增的环境变量块之后；
- `03` 与其它补丁无重叠文件，可独立应用（但为保持测试用例编号连续，仍建议按序）。

在仓库根目录执行：

```powershell
git apply --check patches/01-config-fail-closed.patch
git apply patches/01-config-fail-closed.patch
git apply patches/02-trusted-proxy-client-ip.patch
git apply patches/03-verification-code-transaction.patch
git apply patches/04-cors-whitelist.patch
```

回滚（逆序）：

```powershell
git apply -R patches/04-cors-whitelist.patch
git apply -R patches/03-verification-code-transaction.patch
git apply -R patches/02-trusted-proxy-client-ip.patch
git apply -R patches/01-config-fail-closed.patch
```

## 3. 各补丁改动说明

### 01 — 配置 fail-closed（高危 1）

- `config.py`
  - `app_env` 默认值 `local` → `production`：未显式声明环境时按最严格策略校验，忘记配置会启动失败而不是静默降级。
  - `jwt_secret` 由"硬编码默认密钥"改为必填字段 `Field(min_length=32)`：代码中不再存在任何可用密钥，缺失即启动失败。
  - `sms_debug_mode` 默认 `true` → `false`：验证码明文不再随响应返回，本地调试需显式打开。
  - 校验器新增：`app_env` 非 `local/test` 且 `sms_debug_mode=true` 时拒绝启动（原逻辑只在 staging/production 拒绝示例密钥，长度校验移交 `Field`）。
- `.env.example`：补充"未设置 APP_ENV 按 production 校验""JWT_SECRET 必填"等说明，示例值本身不变。
- `tests/conftest.py`：在导入 `app` 之前注入 `APP_ENV=test`、测试专用 `JWT_SECRET`、`SMS_DEBUG_MODE=true`（配置改为 fail-closed 后测试进程必须自带环境）。

**影响范围**：所有启动路径（uvicorn、pytest、脚本）。开发者本地必须显式 `APP_ENV=local`，否则按生产校验并可能因示例密钥被拒。

**验证**（已在临时工作树实测）：

```
无 JWT_SECRET                => 拒绝：Field required
生产环境 + 示例密钥           => 拒绝：生产环境必须通过环境变量 JWT_SECRET 注入独立密钥
生产环境 + 回显验证码         => 拒绝：非本地环境必须关闭 SMS_DEBUG_MODE
本地环境 + 回显验证码         => 允许
生产环境 + 显式密钥 + 关闭回显 => 允许
```

### 02 — 可信代理解析客户端 IP（高危 3）

- `config.py`：新增 `trusted_proxy_ips`（逗号分隔，默认空）与只读属性 `trusted_proxy_set`。
- `app/utils/net.py`（新增）：`resolve_client_ip(peer, xff, trusted)` 纯函数。
  - peer 不在可信列表 → 直接返回 peer，**忽略** `X-Forwarded-For`（防伪造头绕过限流）；
  - peer 在可信列表 → 从右向左跳过可信代理，取第一个非可信地址（真实客户端）；
  - 无 XFF 或整链均为可信代理 → 回退 peer。
- `routers/auth.py`：`_client_ip` 改为调用上述函数；验证码、注册、登录三处限流键随之生效。
- `.env.example`：新增 `TRUSTED_PROXY_IPS=` 项与说明。

**影响范围**：仅限流键的取值。默认空 = 直连部署，行为与现状一致；只有配置了可信代理才会读取 XFF。

**已知限制**：不做端口/IPv6 括号形式归一化；若把公网地址写进可信列表，攻击者仍可伪造 XFF，务必只填本机反代/网关地址。

### 03 — 验证码与注册写入同一事务（高危 4）

- `services/verification.py`：`consume_code(..., commit: bool = True)`；成功消费时可选择不提交，交给调用方事务。
- `services/auth.py`：`register` 顺序调整为
  `查重手机号 → 校验密码策略 → 消费验证码（commit=False） → 创建用户/会话 → 一次提交`。
  - 密码不合规、手机号已注册时验证码不再作废，用户可立即改错重试（不再等 60 秒冷却）；
  - 创建用户失败（如并发唯一键冲突）回滚时，验证码的 `consumed_at` 一并回滚。
- `tests/test_auth.py`：新增 2 条用例（弱密码不烧码、重复手机号不消费码）。

**行为兼容性**：对外错误码与响应结构完全不变；仅"验证码是否被作废"这一副作用变化。

### 04 — CORS 白名单（前端跨域）

- `config.py`：新增 `cors_allow_origins`（逗号分隔，默认空）、`cors_allow_credentials`（默认 `true`）、属性 `cors_origin_list`；校验器拒绝 `*` 与 credentials 同开。
- `main.py`：仅当白名单非空时注册 `CORSMiddleware`，且注册在自定义 `request_context` 之后（位于最外层），保证异常响应同样带跨域头；`expose_headers` 暴露 `X-Request-Id`、`X-API-Version`。
- `.env.example`：新增 `CORS_ALLOW_ORIGINS=http://localhost:5173`。
- 测试：`tests/test_cors.py` 覆盖预检放行、普通响应带头、非白名单来源被拒。

**影响范围**：默认空 = 不注册中间件，行为与现状完全一致；配置后需重启进程生效。

**注意**：`allow_headers=["*"]` 会放行 `Authorization`；上线时白名单必须写具体前端域名，不要使用 `*`。

## 4. 上线前必须配置的环境变量

| 变量 | 是否必填 | 生产建议值 | 说明 |
|---|---|---|---|
| `APP_ENV` | 建议显式 | `production` | 默认已是 `production`，仍建议在部署配置中显式声明 |
| `JWT_SECRET` | **必填** | 32 字符以上随机串 | 不再有默认值；缺失或短于 32 字符直接启动失败；不得以 `dev-only-insecure` 开头用于 staging/production |
| `SMS_DEBUG_MODE` | 建议显式 | `false` | 默认已关闭；非 local/test 环境开启会直接拒绝启动 |
| `CORS_ALLOW_ORIGINS` | 前端直连时必填 | `https://<前端域名>` | 逗号分隔；留空则不注册 CORS |
| `CORS_ALLOW_CREDENTIALS` | 按需 | `true` | 与 `*` 互斥，启动校验会拦截 |
| `TRUSTED_PROXY_IPS` | 反代部署时必填 | `127.0.0.1`（或网关地址） | 留空表示直连；填写后才采信 `X-Forwarded-For` |
| `DATABASE_URL` | 生产必填 | MySQL/实际库地址 | 默认仍是 SQLite 文件 |

本地开发最小配置（`.env`）：

```dotenv
APP_ENV=local
JWT_SECRET=dev-only-insecure-secret-change-me-32bytes!
SMS_DEBUG_MODE=true
CORS_ALLOW_ORIGINS=http://localhost:5173
```

## 5. 应用后验证步骤

1. **单元测试与静态检查**（在 `backend` 目录，使用 `backend/.venv`）：

   ```powershell
   .\.venv\Scripts\python.exe -m pytest
   .\.venv\Scripts\python.exe -m ruff check app tests
   ```

   预期：`40 passed`（基线 28 + 本批新增 12），ruff `All checks passed!`。

2. **fail-closed 启动校验**：清空 `JWT_SECRET` 启动应失败；`APP_ENV=production` + 示例密钥应失败；`APP_ENV=production` + `SMS_DEBUG_MODE=true` 应失败。

3. **CORS**：

   ```powershell
   curl.exe -i -X OPTIONS http://127.0.0.1:8000/api/v1/auth/login `
     -H "Origin: http://localhost:5173" -H "Access-Control-Request-Method: POST"
   ```

   预期：200 且带 `access-control-allow-origin: http://localhost:5173`；换成未配置来源应为 400。

4. **可信代理**：直连时携带伪造 `X-Forwarded-For: 1.2.3.4` 发起注册，触发 429 后 `Retry-After` 仍按真实 peer 计算（即伪造头无效）；配置 `TRUSTED_PROXY_IPS` 后再经验证代理透传，限流按真实客户端 IP 区分。

5. **回归**：验证码 → 注册 → 登录 → 刷新 → 登出全链路；并额外验证"弱密码失败后同一个验证码仍可成功注册"。

## 6. 本批未覆盖（仍需后续处理）

- 高危 2：内存限流器键永不淘汰、`--workers>1` 时限额按实例放大（需 Redis 或淘汰策略）。
- 中危：按手机号锁定造成的定向 DoS、禁用账号状态可枚举、刷新并发无原子性、访问令牌撤销未校验归属。
- 数据库仍用 `create_all`，未引入 Alembic 迁移。
