---
id: sql-query
title: SQL 查询与数据分析
category: 计算机类
tags:
  - SQL
  - 数据分析
  - 数据库
audience:
  - 实习
  - 应届
  - 社招
level: INTERMEDIATE
minutes: 60
status: PUBLISHED
sort_weight: 90
---

# SQL 查询与数据分析

后端、数据分析、产品运营岗位的共同基础：把业务问题翻译成可验证的查询。

## 学习目标

- 熟练使用 `SELECT / WHERE / GROUP BY / HAVING / ORDER BY`；
- 理解聚合、去重、窗口函数的使用边界；
- 能写出带索引友好的查询，并解释执行计划。

## 建议路径

1. **单表查询**：条件过滤、排序、分页、`DISTINCT`。
2. **聚合**：`COUNT/SUM/AVG`、`GROUP BY`、`HAVING` 与 `WHERE` 的区别。
3. **多表**：`INNER/LEFT JOIN`、一对多导致的重复计数问题。
4. **窗口函数**：`ROW_NUMBER`、`RANK`、按分区求占比。
5. **性能**：`EXPLAIN`、避免在索引列上做函数运算、只取需要的列。

## 示例：按城市统计岗位与占比

```sql
SELECT city,
       COUNT(*) AS job_count,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS ratio_pct
FROM jobs
WHERE status = 'PUBLISHED'
GROUP BY city
ORDER BY job_count DESC
LIMIT 10;
```

## 常见坑

- `LEFT JOIN` 后 `COUNT(*)` 会把未匹配行也算进去，应改为 `COUNT(child.id)`；
- `WHERE` 在分组前过滤，`HAVING` 在分组后过滤；
- 分页查询要固定排序字段，否则翻页可能重复或漏行。

## 练习建议

- 用同一份数据分别写“按城市”“按技能”“按学历”三个聚合；
- 给每个查询补一句业务解释；
- 对比加索引前后的执行时间，记录差异原因。
