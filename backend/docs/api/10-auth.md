# 认证接口

统一前缀 `/api/v1`。请求体为严格模式（未知字段返回 `422`），手机号需为 11 位大陆号码。

## 1. 发送注册验证码

`POST /auth/verification-codes`

```json
{ "phone": "13800000000", "scene": "REGISTER" }
```

- 成功 `200`：`data = { "debug_code": "123456" }`（仅本地调试开启 `SMS_DEBUG_MODE` 时返回）
- 注册关闭：`403 / 30010`
- 频率限制：`429 / 10004`

## 2. 注册

`POST /auth/register`

```json
{
  "phone": "13800000000",
  "code": "123456",
  "password": "passw0rd123",
  "nickname": "可选昵称",
  "agree_terms": true
}
```

- 成功 `201`：`data = { "user": AuthUser, "tokens": TokenPair }`
- 手机号已注册：`409 / 30001`
- 密码不满足策略：`422 / 30004`
- 注册关闭：`403 / 30010`

## 3. 登录

`POST /auth/login`

```json
{ "phone": "13800000000", "password": "passw0rd123" }
```

- 成功 `200`：`data = { "user": AuthUser, "tokens": TokenPair }`
- 账号或密码错误：`401 / 30001`
- 账号禁用：`403 / 30005`
- 失败次数过多：`429 / 30016`

## 4. 刷新令牌

`POST /auth/refresh`

```json
{ "refresh_token": "<token>" }
```

返回新的 `TokenPair`；刷新令牌轮换后旧值在宽限期内仍可用，超出宽限重复使用按失窃处理并吊销该会话。

## 5. 退出登录

`POST /auth/logout`

```json
{ "refresh_token": "<token>", "logout_all": false }
```

## 6. 修改密码

`PUT /users/me/password`

```json
{ "old_password": "old-passw0rd", "new_password": "new-passw0rd" }
```

成功后吊销该用户全部会话。

## AuthUser 字段

```json
{
  "id": "uuid",
  "phone": "138****0000",
  "nickname": "同学_0000",
  "avatar_url": null,
  "status": "ACTIVE",
  "role": "USER",
  "entitlement_type": "STANDARD",
  "quota_remaining": 10,
  "resume_quota_mode": "FREE_WINDOW",
  "resume_free": { "active": true, "ends_at": "...", "window_days": 14 },
  "created_at": "2026-01-01T00:00:00Z"
}
```

