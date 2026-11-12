---
id: python-foundation
title: Python 基础与数据处理
category: 计算机类
tags:
  - Python
  - pandas
  - 数据处理
  - NumPy
  - 数据清洗
audience:
  - 实习
  - 应届
level: BEGINNER
minutes: 90
status: PUBLISHED
sort_weight: 100
---

# Python 基础与数据处理

## 这篇解决什么问题

很多同学的“会 Python”停留在能跑通教程，遇到真实 CSV 就卡在读入、空值、类型和分组上。本文用一份公开数据集走完读入 → 校验 → 清洗 → 聚合 → 导出 → 结论，强调脚本可重复运行、结果可核查，而不是只交一个跑过一次的 notebook。

## 前置知识

- 会变量、列表、字典、循环与函数，能看懂报错行号。
- 装好 Python 3.10 及以上，会用 `pip` 和虚拟环境。
- 了解 CSV 的行列结构，知道均值、中位数、分位数的基本含义。

## 知识点拆解

### 知识点 1：语法与容器

**概念**：练列表与字典推导式、切片、`enumerate`、`zip`，以及字符串的 `strip`、`split`、`replace`。

**为什么重要**：用 `pathlib.Path` 读写文件，避免手工拼接路径。把一段重复代码抽成函数，参数带默认值，并给函数写一句说明它接收什么、返回什么。

**易错点**：在循环里逐行 `append` 到 DataFrame，数据量稍大就极慢；应先收集成列表再一次性构造。

**可执行练习**：下载一份公开 CSV，写脚本输出行数、字段类型、空值比例和重复行数。

### 知识点 2：函数、模块与异常

**概念**：把脚本拆成 `main()` 与若干工具函数，让每个函数只做一件事。

**为什么重要**：异常只捕获预期类型，例如 `except ValueError`，不要裸写 `except:`。用 `logging` 记录开始时间、输入文件与行数，比满屏 `print` 更容易排查。每写完一个函数，先用最小输入手动跑一遍，再补异常分支，避免函数层层堆叠后才集中调试。

**易错点**：不看 `dtype` 直接计算，字符串列求均值只会报错或得到错误结果。

**可执行练习**：用 `argparse` 支持 `--file` 与 `--top`，文件不存在时给出能看懂的报错。

### 知识点 3：读取与校验

**概念**：用 `pd.read_csv(path, dtype={...}, na_values=[...])` 控制类型与空值。

**为什么重要**：读完后第一件事是看 `shape`、`dtypes`、`isna().sum()`、`duplicated().sum()`，而不是直接 `groupby`。用 `assert` 校验行数大于零、关键列非空、数值在合理区间，防止静默读错文件。

**易错点**：`dropna()` 不加 `subset`，把整行有效数据一起删掉。

**可执行练习**：按城市统计岗位数与平均薪资，输出前 10 行到 CSV，并附一句结论。

### 知识点 4：清洗与聚合

**概念**：需要能说明并实际使用 `dropna(subset=[...])`、`fillna`、`astype`、`str.strip`、`to_datetime`。

**为什么重要**：聚合用命名写法 `agg(job_count=("title", "size"), avg_salary=("salary", "mean"))`，结果列名更清楚。`merge` 前先检查连接键是否唯一，否则行数会成倍增长。排序后再取 `head`，避免结果顺序不稳定。

**易错点**：`merge` 不检查键唯一性，行数翻倍却以为数据变多了。

**可执行练习**：故意把数值列读成字符串，观察 `dtypes` 与聚合结果，再修正类型后对比。

### 知识点 5：输出与复现

**概念**：用 `to_csv(index=False)` 或 `to_excel` 输出结果，保留中间汇总表方便复核。

**为什么重要**：参数放进 `argparse`，支持 `--file` 与 `--top`。固定随机种子，记录数据版本、运行时间与结果摘要。最后把 notebook 逻辑迁到 `.py`，确保换一台机器也能一次跑通。```python import pandas as pd df = pd.read_csv("data.csv") assert len(df) > 0, "数据为空" summary = ( df.dropna(subset=["city"]) .assign(salary=pd.to_numeric(df["salary"], errors="coerce")) .groupby("city", as_index=False) .agg(job_count=("title", "size"), avg_salary=("salary", "mean")) .sort_values("job_count", ascending=False) ) print(summary.head(10)) ```

**易错点**：裸 `except:` 吞掉所有异常，脚本显示“成功”但结果为空。

**可执行练习**：用 `assert` 检查行数与关键列，构造一个空文件用例，确认脚本会明确失败。

## 可执行练习

1. 下载一份公开 CSV，写脚本输出行数、字段类型、空值比例和重复行数。
2. 用 `argparse` 支持 `--file` 与 `--top`，文件不存在时给出能看懂的报错。
3. 按城市统计岗位数与平均薪资，输出前 10 行到 CSV，并附一句结论。
4. 故意把数值列读成字符串，观察 `dtypes` 与聚合结果，再修正类型后对比。
5. 用 `assert` 检查行数与关键列，构造一个空文件用例，确认脚本会明确失败。
6. 把 notebook 里的步骤改写成 `.py` 脚本，并补一份依赖清单。

## 常见误区

- 在循环里逐行 `append` 到 DataFrame，数据量稍大就极慢；应先收集成列表再一次性构造。
- 不看 `dtype` 直接计算，字符串列求均值只会报错或得到错误结果。
- `dropna()` 不加 `subset`，把整行有效数据一起删掉。
- `merge` 不检查键唯一性，行数翻倍却以为数据变多了。
- 裸 `except:` 吞掉所有异常，脚本显示“成功”但结果为空。
- 只保留 notebook，不写可执行脚本和依赖清单，换台机器就跑不起来。

## 参考链接

- Python 官方教程：https://docs.python.org/zh-cn/3/tutorial/
- pandas 官方文档：https://pandas.pydata.org/docs/
- UCI 公开数据集：https://archive.ics.uci.edu/
- Real Python pandas 教程：https://realpython.com/pandas-python-explore-dataset/
