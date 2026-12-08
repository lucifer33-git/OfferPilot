# 管理员角色接口

管理端接口统一要求 Bearer Token，角色以 `users.role` 为准：

| 角色 | 权限 |
| --- | --- |
| `USER` | 普通用户 |
| `SCHOOL_ADMIN` | 管理员：资源、反馈与内容审核 |
| `SUPER_ADMIN` | 超级管理员：全部后台功能 + 管理员管理 |

## 管理员列表

`GET /admin/admins?page=1&page_size=20`（仅 `SUPER_ADMIN`）

返回 `{ items, total, page, page_size, has_next }`；`items[].phone` 为脱敏值。

## 授予 / 变更角色

`PUT /admin/admins/{phone}`（仅 `SUPER_ADMIN`）

```json
{ "role": "SCHOOL_ADMIN" }
```

- `role` 仅接受 `SCHOOL_ADMIN` / `SUPER_ADMIN`
- 手机号必须已注册，否则 `404 / 30002`
- 每次实际变更写一条 `admin_role_audits` 审计

## 撤销管理员

`DELETE /admin/admins/{phone}`（仅 `SUPER_ADMIN`）

账号保留，角色降为 `USER`。

## 约束

- 不能降级或撤销系统中最后一个 `SUPER_ADMIN`：`409 / 90003`
- 非 `SUPER_ADMIN` 调用管理接口：`403 / 20008`
- 管理员列表/变更均不返回密码哈希等敏感字段
