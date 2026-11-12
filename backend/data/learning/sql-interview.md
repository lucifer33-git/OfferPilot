---
id: sql-interview
title: SQL 从入门到面试（含窗口函数与常见题型）
category: 计算机类
audience:
  - 实习
  - 应届
level: BEGINNER
minutes: 45
status: PUBLISHED
sort_weight: 95
tags:
  - SQL
  - 窗口函数
  - 数据库
prerequisites:
  - 了解表格、行、列与主键的基本概念
  - 能安装并运行一个本地数据库
---

# SQL 从入门到面试（含窗口函数与常见题型）

## 这篇解决什么问题

SQL 面试通常不考冷门语法，而是考三件事：能否把业务问题翻译成集合运算、能否处理 NULL 与重复、能否在 15 分钟内写出可解释的查询。本文给出一条 5 阶段路线和 4 类高频题型模板，全部可以在本地数据库里跑通。

面试环境常见 MySQL 8、PostgreSQL 或 SQLite。三者窗口函数语法接近，日期函数有差异。本文示例以通用写法为主，涉及日期运算时会单独标注。

## 前置知识

- 知道 SELECT、WHERE、JOIN、GROUP BY 的作用。
- 本地装好 SQLite（命令行）或 MySQL 8，能用 `.mode column`、`.headers on` 查看结果。
- 准备两张表：`orders(order_id, user_id, order_date, amount, city)` 与 `users(user_id, city, register_date)`。

## 知识点拆解

### 知识点 1：基础查询

**概念**：练 SELECT、WHERE、ORDER BY、LIMIT、DISTINCT、COUNT、SUM、AVG、MIN/MAX。

**为什么重要**：重点理解 `COUNT(*)` 统计行数，`COUNT(column)` 跳过 NULL，`AVG(column)` 的分母也不含 NULL。完成 30 道单表题。

**易错点**：`NOT IN` 遇到 NULL 会返回空结果，改用 `NOT EXISTS` 或先过滤 NULL。

**可执行练习**：用 SQLite 建上述两张表，造 20 个用户、100 条订单，其中包含 NULL 城市、重复订单、未下单用户。

### 知识点 2：多表与聚合

**概念**：需要能说明并实际使用 INNER JOIN、LEFT JOIN、GROUP BY、HAVING、子查询、UNION ALL。

**为什么重要**：练“每个城市订单量”“从未下单的用户”“每月新客数”。完成 20 道题，每题写一句口径说明。

**易错点**：JOIN 键不唯一会导致行数膨胀，聚合结果偏大；先用 `COUNT(DISTINCT 键)` 检查基数。

**可执行练习**：写出“每个城市订单金额前 3 的用户”，并用 `RANK` 与 `ROW_NUMBER` 各写一遍，比较结果差异。

### 知识点 3：窗口函数

**概念**：先记执行顺序：FROM → WHERE → GROUP BY → HAVING → 窗口计算 → SELECT → ORDER BY → LIMIT。

**为什么重要**：窗口函数不能直接写在 WHERE 里，需要先用 CTE 包一层。- `ROW_NUMBER()`：同分也给不同序号，适合“取前 N 条”。- `RANK()`：同分同名次，后续名次跳号；`DENSE_RANK()` 不跳号。- `LAG/LEAD`：取上一行/下一行，做环比、首次行为。- `SUM(...) OVER (PARTITION BY ... ORDER BY ...)`：累计求和，注意默认帧范围。**每组取前 N**： ```sql WITH ranked AS ( SELECT city, job_title, salary, ROW_NUMBER() OVER (PARTITION BY city ORDER BY salary DESC) AS rn FROM jobs WHERE salary IS NOT NULL ) SELECT city, job_title, salary FROM ranked WHERE rn <= 3; ``` **月环比**： ```sql SELECT month, revenue, LAG(revenue) OVER (ORDER BY month) AS prev_revenue, ROUND( (revenue - LAG(revenue) OVER (ORDER BY month)) / NULLIF(LAG(revenue) OVER (ORDER BY month), 0), 4 ) AS mom_rate FROM monthly_revenue; ``` `NULLIF` 用来避免除零；如果上一月为 0，结果返回 NULL 而不是报错。**留存 cohort**： ```sql WITH first_order AS ( SELECT user_id, MIN(substr(order_date, 1, 7)) AS cohort_month FROM orders GROUP BY user_id ) SELECT f.cohort_month, substr(o.order_date, 1, 7) AS activity_month, COUNT(DISTINCT o.user_id) AS active_users FROM first_order f JOIN orders o ON o.user_id = f.user_id GROUP BY f.cohort_month, substr(o.order_date, 1, 7) ORDER BY f.cohort_month, activity_month; ``` **连续登录（gaps-and-islands）**：核心是“日期减去行号”，连续日期的差值相同。PostgreSQL 可直接 `log_date - ROW_NUMBER()`；MySQL 需用 `DATE_SUB(log_date, INTERVAL rn DAY)`。写完后按 `user_id, grp` 分组，`HAVING COUNT(*) >= 7` 筛出连续 7 天。

**易错点**：把窗口函数写在 WHERE 里，导致语法错误；正确做法是 CTE 包一层。

**可执行练习**：计算“每月新客的次月留存率”，要求分母是当月新客数，分子是次月有订单的新客数。

### 知识点 4：业务题型

**概念**：限时练 10 道：Top N、同环比、留存、连续登录、中位数、去重、累计占比、新老客拆分、复购间隔、漏斗转化。

**为什么重要**：每题先写“输入表、输出粒度、口径、边界条件”，再写 SQL。

**易错点**：用 `ROW_NUMBER` 取 Top N 却不写确定的第二排序键，同分时结果不稳定。

**可执行练习**：找出“连续 3 天有订单的用户”，用窗口函数实现。

### 知识点 5：性能与口径

**概念**：学 `EXPLAIN` 看执行计划，理解索引、避免在索引列上做函数运算、少用 `SELECT *`、大表 JOIN 前先过滤。

**为什么重要**：准备 3 个“数据口径不一致”的追问题：时区、重复订单、退款、测试账号、跨月归属。

**易错点**：计算比率时不处理分母为 0，面试官会追问边界情况。

**可执行练习**：用 `EXPLAIN` 对比“先 JOIN 再过滤”和“先过滤再 JOIN”的执行计划。

## 可执行练习

1. 用 SQLite 建上述两张表，造 20 个用户、100 条订单，其中包含 NULL 城市、重复订单、未下单用户。
2. 写出“每个城市订单金额前 3 的用户”，并用 `RANK` 与 `ROW_NUMBER` 各写一遍，比较结果差异。
3. 计算“每月新客的次月留存率”，要求分母是当月新客数，分子是次月有订单的新客数。
4. 找出“连续 3 天有订单的用户”，用窗口函数实现。
5. 用 `EXPLAIN` 对比“先 JOIN 再过滤”和“先过滤再 JOIN”的执行计划。
6. 验收：以上 5 题能在 60 分钟内完成，且能口头解释每一步为什么这样写。

## 常见误区

- `NOT IN` 遇到 NULL 会返回空结果，改用 `NOT EXISTS` 或先过滤 NULL。
- JOIN 键不唯一会导致行数膨胀，聚合结果偏大；先用 `COUNT(DISTINCT 键)` 检查基数。
- 把窗口函数写在 WHERE 里，导致语法错误；正确做法是 CTE 包一层。
- 用 `ROW_NUMBER` 取 Top N 却不写确定的第二排序键，同分时结果不稳定。
- 计算比率时不处理分母为 0，面试官会追问边界情况。
- 只背题不写口径。面试官更在意你是否知道“这行数据代表什么”。

## 参考链接

- SQLite 窗口函数官方文档：https://www.sqlite.org/windowfunctions.html
- MySQL 8.0 窗口函数官方文档：https://dev.mysql.com/doc/refman/8.0/en/window-function-descriptions.html
- PostgreSQL 窗口函数教程：https://www.postgresql.org/docs/current/tutorial-window.html
- LeetCode 高频 SQL 50 题（公开题单）：https://leetcode.cn/studyplan/sql-free-50/
- SQLZoo 公开交互教程：https://sqlzoo.net/wiki/SQL_Tutorial
