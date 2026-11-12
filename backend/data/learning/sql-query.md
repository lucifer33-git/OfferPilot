---
id: sql-query
title: SQL 查询与数据分析
category: 计算机类
tags:
  - SQL
  - 数据分析
  - 数据库
  - JOIN
  - 窗口函数
  - 执行计划
audience:
  - 实习
  - 应届
  - 社招
level: INTERMEDIATE
minutes: 80
status: PUBLISHED
sort_weight: 90
---

# SQL 查询与数据分析

## 这篇解决什么问题

业务方问“为什么本月新增用户少了”，能直接回答的人，通常不是背函数最多的，而是能把问题拆成口径、表、过滤条件与对照组的。本文用一条从需求到结论的链路：明确口径 → 单表过滤 → 聚合 → 多表关联 → 窗口函数 → 执行计划检查。目标是写出别人能复核、数据库能高效执行的查询。

## 前置知识

- 会建表、插数据，理解主键、外键与索引的作用。
- 知道 `SELECT ... FROM ... WHERE ... GROUP BY` 的逻辑执行顺序不是书写顺序。
- 有一个可练习的数据库，MySQL、PostgreSQL 或 SQLite 均可。

## 知识点拆解

### 知识点 1：口径与单表

**概念**：先写清指标定义：统计哪个时间范围、按什么维度、去重口径是什么。

**为什么重要**：练 `WHERE`、`ORDER BY`、`LIMIT`、`DISTINCT`，并验证 `COUNT(*)`、`COUNT(col)`、`COUNT(DISTINCT col)` 三者结果为什么不同。用 `EXPLAIN` 对比一次全表扫描与走索引的差别。

**易错点**：口径没定义就写 SQL，数字对不上时无法判断是数据问题还是口径问题。

**可执行练习**：用一份岗位数据表，分别按城市、技能、学历写三个聚合查询，并为每个指标写一句口径说明。

### 知识点 2：聚合与分组

**概念**：需要能说明并实际使用 `GROUP BY`、`HAVING`、聚合函数与 `NULL` 的行为。

**为什么重要**：`WHERE` 在分组前过滤，`HAVING` 在分组后过滤；`SUM` 和 `AVG` 遇到 `NULL` 时的处理规则要用 `COALESCE` 或 `IFNULL` 显式兜底。写查询前先回答“结果里一行代表什么”，再决定分组键。

**易错点**：`LEFT JOIN` 后把右表条件写进 `WHERE`，外连接静默变成内连接，漏掉本该保留的行。

**可执行练习**：构造一对多关联，比较 `COUNT(*)` 与 `COUNT(DISTINCT id)` 的结果差异，解释差额来源。

### 知识点 3：多表关联

**概念**：区分 `INNER JOIN`、`LEFT JOIN`、`FULL JOIN` 各自保留哪一侧。

**为什么重要**：一对多关联后 `COUNT(*)` 会被放大，应改为 `COUNT(DISTINCT 主键)`，或先在子查询里聚合再关联。给连接列建索引，并用 `EXPLAIN` 观察连接顺序。`LEFT JOIN` 后把右表过滤条件写进 `WHERE`，外连接会静默退化成内连接，这是最常见的错误之一。

**易错点**：一对多关联直接用 `COUNT(*)`，结果被放大却毫无察觉。

**可执行练习**：用 `LEFT JOIN` 统计“没有投递记录的岗位”，分别把条件放在 `ON` 与 `WHERE`，对比结果行数。

### 知识点 4：窗口函数

**概念**：需要能说明并实际使用 `ROW_NUMBER`、`RANK`、`DENSE_RANK` 与 `SUM() OVER (PARTITION BY ...)`。

**为什么重要**：用于组内排序、Top N、环比和占比。窗口函数不能直接写在 `WHERE` 中，需要套一层子查询或 CTE。取 Top N 时先想清楚并列名次怎么处理：`ROW_NUMBER` 只留一个，`RANK` 会把并列一起留下。

**易错点**：分页只写 `LIMIT/OFFSET` 不写稳定排序，翻页出现重复行或漏行。

**可执行练习**：用窗口函数求每个城市薪资排名前 3 的岗位，并说明并列时你会选 `RANK` 还是 `ROW_NUMBER`。

### 知识点 5：性能与交付

**概念**：只取需要的列，避免在索引列上套 `DATE()`、`LOWER()` 或发生隐式类型转换。

**为什么重要**：分页查询必须带稳定排序键，否则翻页会重复或漏行。用 `EXPLAIN` 检查是否出现全表扫描、临时表和文件排序。最后给查询补一句业务解释、口径说明与已知限制，方便他人复核。```sql WITH ranked AS ( SELECT city, title, salary, ROW_NUMBER() OVER (PARTITION BY city ORDER BY salary DESC) AS rn FROM jobs WHERE status = 'PUBLISHED' ) SELECT city, SUM(COUNT(*)) OVER () AS total_jobs, * FROM ranked WHERE rn <= 3; ```

**易错点**：在索引列上做函数运算或隐式类型转换，索引失效但语法完全正确。

**可执行练习**：对同一查询执行 `EXPLAIN`，记录加索引前后的扫描行数与耗时，写下一句结论。

## 可执行练习

1. 用一份岗位数据表，分别按城市、技能、学历写三个聚合查询，并为每个指标写一句口径说明。
2. 构造一对多关联，比较 `COUNT(*)` 与 `COUNT(DISTINCT id)` 的结果差异，解释差额来源。
3. 用 `LEFT JOIN` 统计“没有投递记录的岗位”，分别把条件放在 `ON` 与 `WHERE`，对比结果行数。
4. 用窗口函数求每个城市薪资排名前 3 的岗位，并说明并列时你会选 `RANK` 还是 `ROW_NUMBER`。
5. 对同一查询执行 `EXPLAIN`，记录加索引前后的扫描行数与耗时，写下一句结论。
6. 把一条复杂查询改写成 CTE，要求每一步都能单独运行并检查中间结果。

## 常见误区

- 口径没定义就写 SQL，数字对不上时无法判断是数据问题还是口径问题。
- `LEFT JOIN` 后把右表条件写进 `WHERE`，外连接静默变成内连接，漏掉本该保留的行。
- 一对多关联直接用 `COUNT(*)`，结果被放大却毫无察觉。
- 分页只写 `LIMIT/OFFSET` 不写稳定排序，翻页出现重复行或漏行。
- 在索引列上做函数运算或隐式类型转换，索引失效但语法完全正确。
- 只看查询结果不看执行计划，数据量一大就超时，也无法解释慢在哪里。

## 参考链接

- MySQL 官方文档：https://dev.mysql.com/doc/refman/8.0/en/
- PostgreSQL 官方文档：https://www.postgresql.org/docs/
- SQLBolt 交互式练习：https://sqlbolt.com/
- Use The Index, Luke：https://use-the-index-luke.com/
