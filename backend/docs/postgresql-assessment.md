# PostgreSQL 兼容性评估（只读结论）

> 日期：2026-11-07 · 范围：当前 `backend` 代码与 19 条迁移（head = `0019_learning_resource_requests`）
> 前提：**不实际连库、不改代码**。本文只回答“换到 CloudBase 体验版 PostgreSQL 会发生什么”，以及“值不值得换”。

## 结论先行

1. **代码层换 PG 不难**：迁移全部可执行，没有必须重写的 SQLite/MySQL 专属写法；真正要改的是驱动依赖、连接池参数、备份脚本。
2. **不建议为了“体验版赠送”迁 PG**：当前 MySQL 已经跑通并有完整初始化/校验链路，PG 带来的收益（免费额度）小于迁移与运维成本。
3. **最大的阻塞不在代码，在 CloudBase 数据库的网络可达性**：托管数据库通常只允许同环境内网访问，外部服务器大概率连不上。代码层无法确认，必须在控制台验证。这一项不通过，后面所有工作都不成立。
4. **数据库不是当前上线的瓶颈**。上线瓶颈是“公测名额/邀请码、备份与回滚、真实用户验证”；数据库已经能工作，换库只是部署选择，不会让产品更早可用。

## 1. 换到 PostgreSQL 要改哪里

| 位置 | 现状 | 换 PG 要做什么 | 等级 |
|---|---|---|---|
| `backend/requirements.txt` | 已装 `aiomysql` / `pymysql` | 增加 `asyncpg`；如需同步备份脚本再加 `psycopg[binary]` | **必须改** |
| `backend/.env` | `mysql+aiomysql://...` | 改为 `postgresql+asyncpg://user:pass@host:5432/db?ssl=...`；密码只放 `.env` | **必须改** |
| `backend/app/core/config.py` | `database_url` 仅做字符串保存；`validate_runtime()` 只拦 SQLite | 无需新增分支；PG URL 会自然通过。建议补一条“生产必须是 MySQL/PostgreSQL”的显式校验，避免误配 | 建议改 |
| `backend/app/db/session.py` | `create_async_engine(..., pool_pre_ping=True)`；SQLite PRAGMA 分支有 `startswith("sqlite")` 守卫 | PG 不会进入 SQLite 分支；需显式 `pool_size` / `max_overflow` / `pool_recycle`，适配 CloudBase 连接数上限 | **必须改**（参数） |
| `backend/alembic/env.py` | 使用 `settings.database_url` + `async_engine_from_config` | 无需改，`asyncpg` 可直接跑迁移 | 不用动 |
| `backend/scripts/backup_db.py` | **只支持 SQLite**（`sqlite3` backup API） | PG 必须改成 `pg_dump`/逻辑导出 + storage 打包；否则上线后没有可用备份 | **必须改** |
| `backend/scripts/bootstrap_prod.py`<br>`backend/scripts/verify_prod_data.py` | 走 SQLAlchemy，与方言无关 | 无需改 | 不用动 |
| `backend/tests/**` | SQLite 内存库 | 测试仍可跑 SQLite；建议另加一条 PG 冒烟（可选，不是上线必须） | 建议改（可选） |
| `backend/app/db/session.py` 的 `PRAGMA journal_mode=WAL` 等 | 只在 SQLite 分支执行 | PG 无影响 | 不用动 |

连接池建议（单 worker 场景，CloudBase 体验版连接数通常很小）：

```text
pool_size=5
max_overflow=5
pool_recycle=1800
pool_pre_ping=True
```

如果 CloudBase 控制台给的是**连接池地址**（而不是直连地址），`asyncpg` 还需要评估 prepared statement 兼容性；必要时关掉语句缓存。这一点只能在拿到实际连接方式后验证。

## 2. 19 条迁移的 PG 风险

PG 没有 SQLite 的 ALTER 限制，`batch_alter_table` 在 PG 下会走普通 `ALTER TABLE`，不会整表重建。逐条结论：

| 迁移 | 内容 | PG 风险 | 等级 |
|---|---|---|---|
| `0001_baseline_auth` | 三张认证表、字符串主键、唯一索引 | 无。PG 原生支持 | 不用动 |
| `0002_profiles_jobs` | `JSON`、`Text`、`Boolean`、多个索引 | `sa.JSON` 在 PG 是 `JSON` 不是 `JSONB`，可正常读写；本项目只整段读写、不做 JSON 查询，够用 | 不用动 |
| `0003_reports` | 报告/快照、`JSON` 正文 | 同上；无 JSON 路径查询 | 不用动 |
| `0004_entitlement` | 加列 + `UPDATE users SET quota_remaining=10` | PG 可执行；整数列 `server_default="STANDARD"` 实际是字符串默认，PG 会隐式转换 | 不用动 |
| `0005_resumes` | 简历任务、`JSON error` | 无 | 不用动 |
| `0006_market_stats` | 统计表、整数/字符串默认值、`JSON top_skills` | PG 接受 `DEFAULT '0'` 这类字面量并隐式转 integer | 不用动 |
| `0007_study_plans` | 规划/任务表、`server_default`（字符串/整数）、`JSON` | PG 正常；`generated_by` 默认值 `rule-based` 无冲突 | 不用动 |
| `0008_messaging` | 消息表、`Text body` | 无 | 不用动 |
| `0009_user_ai_configs` | `Text api_key_cipher`、计数字段 | 无 | 不用动 |
| `0010_user_student_id` | `batch_alter_table` 改 `phone` 可空 + 唯一索引 | PG 走原生 ALTER，无表重建；唯一索引允许多个 NULL | 不用动 |
| `0011_job_salary_nullable` | `batch` 改薪资列可空 | 同上 | 不用动 |
| `0012_session_replaced_by_unique` | 可空列唯一索引 | PG 允许多个 NULL，语义与 SQLite/MySQL 一致 | 不用动 |
| `0013_market_stats_dimensions` | `batch` 加 `dimension` / `dimension_value`，再建索引 | PG 原生 alter；加带默认值的 NOT NULL 列是元数据操作 | 不用动 |
| `0014_tech_frontier_repos` | `JSON topics`、`Text description` | 无 | 不用动 |
| `0015_agent_knowledge_community` | `Text` 正文、`JSON tags/keywords`、计数字段默认值 | 无 | 不用动 |
| `0016_learning_resources` | 加 `users.role` 默认 USER、资源/审计表、`Text body_markdown`、`JSON` | 无 | 不用动 |
| `0017_team_applications` | 团队申请表；`extra_notes` 已改为无 `server_default` 的 `Text` | PG 原生支持 Text 默认值，但当前写法更稳；无需再改 | 不用动 |
| `0018_job_skill_profiles` | 岗位映射表、`JSON aliases/skills/fallback_tags`、唯一 `role_key` | 无 | 不用动 |
| `0019_learning_resource_requests` | `batch` 加 `note/status`、索引 | PG 原生 alter | 不用动 |

**语义变化（不影响功能，但要知道）**：

- **大小写比较**：MySQL `utf8mb4_unicode_ci` 不区分大小写；PG 默认区分。当前受影响的只有 `slug`、`role_key` 等英文键：PG 下可能出现仅大小写不同的重复值。建议在写入层统一 `lower()`，不需要改迁移。业务主键（学号/手机号）是数字，不受影响。
- **时间戳**：迁移使用无时区 `DateTime`，PG 会存 `timestamp without time zone`；应用层统一按 UTC 写入，行为与现状一致。若以后要用 PG 时区函数，再评估是否改 `timestamptz`。
- **JSON**：`JSON` 不是 `JSONB`。当前没有按 JSON 字段查询/建索引，因此**不用改**；只有以后要做标签 GIN 索引才需要 `JSONB`。

**没有任何一条迁移被判定为“必须改”**。迁移层可以直接 `alembic upgrade head`。

## 3. 工作量与最容易出问题的三处

**工作量判断：**

- 只改代码 + 迁移到全新空库：**0.5–1 人天**（依赖、连接串、连接池、跑迁移、冒烟）。
- 含现有 MySQL 数据搬迁、`pg_dump` 备份脚本改造、双库回归：**2–3 人天**。

**最容易出问题的三处：**

1. **CloudBase 外网可达性/连接方式（最高）**：控制台若只给内网地址，外部服务器无法直连；若是连接池地址，`asyncpg` 参数也要调。代码无法判断，必须先验证。
2. **备份与回滚**：`scripts/backup_db.py` 是 SQLite 专用。换 PG 后如果不改，等于**上线后没有可恢复备份**；这是运维风险，不是功能风险。
3. **一次性数据搬迁**：当前 MySQL 里已有真实初始化数据（学习资源、岗位、统计、岗位映射、账号）。搬家要做导出/导入、字符集/JSON/时间戳核对，还要重新跑一次 `verify_prod_data.py` 和登录/简历冒烟。出错概率高于改代码本身。

## 4. 这对“能不能上线”影响多大

**结论：数据库不是上线瓶颈。**

- 现在 MySQL 已经完成建库、迁移、初始化、校验、接口冒烟，功能可用；
- 换 PG 不会新增任何用户可见功能，只改变部署位置；
- 如果 CloudBase 外网不可达，换 PG 反而会**阻塞上线**，因为要重新解决网络与备份；
- 真正决定公测能否开始的是：名额/邀请码、备份可恢复、真实用户能否注册并完成“规划 → 推荐 → 简历”闭环。这些在当前 MySQL 形态下已经具备。

**建议**：除非 CloudBase 明确提供可被外部服务器直连的公网/白名单地址，并且愿意接受 2–3 人天的搬迁与备份改造，否则不要为了体验版免费额度迁 PG。继续用当前 MySQL 上线更稳。

## 前置阻塞项（必须先由用户在控制台确认）

- CloudBase 数据库是否允许**外部服务器**通过公网/白名单直连？
- 控制台给出的是**直连地址**还是**连接池地址**？端口、SSL 要求是什么？
- 体验版的**最大连接数**、存储上限、是否会自动休眠/回收？
- 是否允许执行 `pg_dump` 或提供逻辑备份导出？

以上任一项不满足，PG 方案不成立；代码层无需提前改。
