---
id: python-foundation
title: Python 基础与数据处理
category: 计算机类
tags:
  - Python
  - pandas
  - 数据处理
audience:
  - 实习
  - 应届
level: BEGINNER
minutes: 45
status: PUBLISHED
sort_weight: 100
---

# Python 基础与数据处理

面向准备实习/校招的同学：用 Python 把“数据读进来、算清楚、讲明白”这条链路走通。

## 学习目标

- 掌握变量、容器、函数、异常处理等基础语法；
- 能用 `pandas` 完成读取、清洗、分组聚合；
- 能把分析结果整理成可复用的脚本和简短结论。

## 建议路径

1. **语法热身（1 天）**：列表/字典推导式、切片、`enumerate`、`zip`、常用字符串方法。
2. **函数与模块（1 天）**：参数默认值、`*args/**kwargs`、把脚本拆成 `main()` + 工具函数。
3. **文件与异常（1 天）**：`pathlib` 读写、`try/except` 只捕获预期异常。
4. **pandas 入门（2 天）**：`read_csv` → `dropna` → `groupby` → `sort_values`。
5. **综合练习（1 天）**：拿一份公开 CSV，输出 3 个业务指标和 1 段结论。

## 必会代码片段

```python
import pandas as pd

df = pd.read_csv("data.csv")
summary = (
    df.dropna(subset=["city"])
      .groupby("city", as_index=False)
      .agg(job_count=("title", "size"), avg_salary=("salary", "mean"))
      .sort_values("job_count", ascending=False)
)
print(summary.head(10))
```

## 练习建议

- 把上面的脚本改成命令行参数：`python analyze.py --file data.csv --top 10`；
- 给每个指标补一行“说明了什么”，避免只贴数字；
- 用 `assert` 检查行数、空值比例，防止静默读错文件。

## 自检问题

- 列表和生成器在什么场景下内存差异明显？
- `groupby` 后 `count` 与 `size` 的区别是什么？
- 为什么不要在循环里反复 `append` 到 DataFrame？
