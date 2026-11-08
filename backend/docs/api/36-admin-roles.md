# 管理员角色管理（v0.7，2026-11-08）

> 角色三档：`USER` / `SCHOOL_ADMIN` / `SUPER_ADMIN`。`users.role` 列宽 `String(16)` 足够，不新建表。
> 线上历史 `role=ADMIN` 由迁移 `0020_school_roles_feedback` 统一转为 `SUPER_ADMIN`；
> 代码不再识别 `ADMIN`，残留旧值访问管理接口只会返回 `403 / 20008`，不会 500。

## 1 权限边界

| 接口 | `USER` | `SCHOOL_ADMIN` | `SUPER_ADMIN` |
|---|---|---|---|
| 资源管理、反馈管理等普通管理接口 | 403 | 允许 | 允许 |
| `/admin/admins*` 管理员管理接口 | 403 | **403** | 允许 |

- 管理员管理接口不提供任何自助提权路径；`SCHOOL_ADMIN` 不能给自己或他人授予/变更角色。
- 未登录：`401 / 20001`；已登录但权限不足：`403 / 20008`。

## 2 配置引导（不硬编码账号）

`ADMIN_BOOTSTRAP_STUDENT_IDS` 支持：

```
学号[:角色[:学校]]
```

- 多个条目逗号分隔；
- 只写学号（历史写法）→ `SUPER_ADMIN`，学校为空；
- 例：`2025111191:SUPER_ADMIN:SUFE,2026123456:SCHOOL_ADMIN:BUPT`。

生效时机：应用启动时对已注册账号生效；该学号后续注册成功时再次命中并自动提升。
账号尚未注册只记日志，不阻断启动。

## 3 管理员列表

```
GET /api/v1/admin/admins?school_code=SUFE&page=1&page_size=20
```

- **鉴权**：Bearer，仅 `SUPER_ADMIN`
- **查询参数**

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `school_code` | string | 否 | `SUFE` / `BUPT` / `WHUT`，按学校筛选 |
| `page` | int | 否 | 默认 1 |
| `page_size` | int | 否 | 默认 20，上限 50 |

- **成功 `200`**

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "items": [
      {
        "id": "0193...",
        "student_id": "20****91",
        "nickname": "同学_1191",
        "role": "SUPER_ADMIN",
        "school_code": "SUFE",
        "status": "ACTIVE",
        "created_at": "2026-11-01T17:30:00+08:00"
      }
    ],
    "page": 1,
    "page_size": 20,
    "total": 1,
    "has_next": false
  }
}
```

学号按既有规则脱敏；列表只返回 `SCHOOL_ADMIN` / `SUPER_ADMIN`。

## 4 授予 / 变更

```
PUT /api/v1/admin/admins/{student_id}
```

- **鉴权**：Bearer，仅 `SUPER_ADMIN`
- **请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `role` | string | 是 | `SCHOOL_ADMIN` / `SUPER_ADMIN` |
| `school_code` | string | 条件 | `SCHOOL_ADMIN` 必填；`SUPER_ADMIN` 可选 |

- **成功 `200`**：`data` 为**裸管理员对象**（不是 `{user: ...}` 包装），字段与列表项一致，
  `role`/`school_code` 为新值。前端按 `data.role` / `data.school_code` 直接读取，不要再兼容包装结构。

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "id": "0193...",
    "student_id": "20****91",
    "nickname": "同学_1191",
    "role": "SCHOOL_ADMIN",
    "school_code": "BUPT",
    "status": "ACTIVE",
    "created_at": "2026-11-01T17:30:00+08:00"
  },
  "request_id": "...",
  "server_time": "..."
}
```

- **幂等**：目标角色与学校均未变化时不写审计、直接返回当前值。

## 5 撤销

```
DELETE /api/v1/admin/admins/{student_id}
```

- **鉴权**：Bearer，仅 `SUPER_ADMIN`
- **成功 `200`**：`message="revoked"`；`data` 为**裸管理员对象**（不是 `{user: ...}` 包装），
  `data.role` 为 `USER`；**账号本身保留**，索引与登录不受影响。

```json
{
  "code": 0,
  "message": "revoked",
  "data": {
    "id": "0193...",
    "student_id": "20****91",
    "nickname": "同学_1191",
    "role": "USER",
    "school_code": "BUPT",
    "status": "ACTIVE",
    "created_at": "2026-11-01T17:30:00+08:00"
  },
  "request_id": "...",
  "server_time": "..."
}
```

- 已是 `USER` 时幂等返回。

## 6 硬约束

1. 不允许把**最后一个** `SUPER_ADMIN` 降级或撤销 → `409 / 90003`（服务端判定，非前端拦截）。
2. 目标学号未注册 → `404 / 30002`。
3. `SCHOOL_ADMIN` 未指定学校、学校代码非法、目标角色非法 → `422 / 10001`。
4. 每次实际变更写一条审计：操作人、目标用户、旧角色、新角色、学校、时间、来源 IP。

## 7 审计表

`admin_role_audits`（迁移 `0020`）：

| 字段 | 说明 |
|---|---|
| `id` | UUID |
| `actor_id` | 操作人（账号删除后置空） |
| `target_user_id` | 目标用户（账号删除后置空） |
| `action` | `GRANT` / `CHANGE` / `REVOKE` |
| `old_role` / `new_role` | 变更前后角色 |
| `school_code` | 变更后的学校 |
| `source_ip` | 来源 IP（经可信代理配置解析） |
| `created_at` | 变更时间 |

## 8 错误码

| HTTP | code | 场景 |
|---|---|---|
| 401 | 20001 | 未登录 |
| 403 | 20008 | 非 `SUPER_ADMIN`（含残留 `role=ADMIN`） |
| 404 | 30002 | 目标学号未注册 |
| 409 | 90003 | 降级/撤销最后一个 `SUPER_ADMIN` |
| 422 | 10001 | 角色或学校参数非法 |
