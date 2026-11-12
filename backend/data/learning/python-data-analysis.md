---
id: python-data-analysis
title: Python 数据分析实操（pandas + 可视化）
category: 计算机类
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 45
status: PUBLISHED
sort_weight: 105
tags:
  - Python
  - pandas
  - 数据清洗
  - 可视化
prerequisites:
  - 会使用变量、列表、字典、函数与 for 循环
  - 本地能运行 Python 3.10 及以上版本
---

# Python 数据分析实操（pandas + 可视化）

## 这篇解决什么问题

pandas 的核心不是“会调 API”，而是建立一套可重复的数据处理流程：读入、检查、清洗、聚合、合并、可视化、导出。本文用一个真实公开数据集走完整条链路，并给出能直接运行的代码。学完后你应该能脱离教程，独立把一份脏 CSV 变成一张能解释的图表。

## 前置知识

- Python 基础：变量、列表、字典、函数、条件与循环。
- 会用命令行创建虚拟环境。Windows PowerShell 下：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install pandas matplotlib openpyxl jupyterlab
```

- 不需要先学机器学习；本文不涉及建模。

## 知识点拆解

### 知识点 1：读入与体检

**概念**：需要能说明并实际使用 `read_csv`、`read_excel` 的常用参数：`header`、`names`、`na_values`、`dtype`、`parse_dates`。

**为什么重要**：数据到手先做五件事： ```python df.shape          # 行数、列数 df.dtypes         # 每列类型 df.head()         # 前几行 df.isna().sum()   # 每列缺失数量 df.describe()     # 数值列分布 ``` 再检查主键是否唯一、分类值是否有前后空格、金额列是否被读成字符串。产出：一份数据体检记录。

**易错点**：在切片上直接赋值，触发 `SettingWithCopyWarning`；需要修改时用 `.copy()` 或在原表上操作。

**可执行练习**：下载 `adult.data`，用 `header=None` 读入，按官方变量说明补列名。

### 知识点 2：清洗与类型转换

**概念**：练缺失值处理（删除、填充、保留并标记）、字符串清洗（`str.strip`、`str.replace`）、类型转换（`to_numeric`、`to_datetime`、`astype("category")`）、去重、异常值识别。

**为什么重要**：原则是“先记录处理规则，再改数据”，不要静默删行。

**易错点**：用 `merge` 前不检查键的唯一性，导致一对多连接后行数暴涨，汇总指标全部偏大。

**可执行练习**：把 `?` 识别为缺失值，统计每列缺失比例；不要直接删除超过 30% 缺失的列，先说明原因。

### 知识点 3：聚合与合并

**概念**：需要能说明并实际使用 `groupby` + `agg`、`pivot_table`、`merge`、`concat`。

**为什么重要**：重点理解 `merge` 的 `how` 与 `validate` 参数，避免多对多连接导致行数膨胀。```python summary = ( df.groupby("education", as_index=False) .agg(avg_hours=("hours_per_week", "mean"), users=("age", "size")) .sort_values("users", ascending=False) ) ```

**易错点**：把缺失值填成 0 却不说明业务含义；收入和工时填 0 会直接改变均值。

**可执行练习**：清洗收入标签：去掉首尾空格和末尾句点，确认只剩两个取值。

### 知识点 4：可视化

**概念**：用 matplotlib 画横向条形图、折线图、散点图。

**为什么重要**：中文环境需要设置字体，否则会出现方框： ```python import matplotlib.pyplot as plt plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"] plt.rcParams["axes.unicode_minus"] = False top = summary.head(8).iloc[::-1] fig, ax = plt.subplots(figsize=(8, 4.5)) ax.barh(top["education"], top["users"]) ax.set_xlabel("样本人数") ax.set_title("不同学历的样本人数") fig.tight_layout() fig.savefig("education_users.png", dpi=150) ```

**易错点**：用 `astype(int)` 转换含缺失的浮点列，直接报错；应先决定填充还是保留缺失。

**可执行练习**：计算不同 `education` 人群的高收入比例，按比例降序排列，保留样本量小于 30 的组并标注“样本不足”。

### 知识点 5：完整分析

**概念**：把前四阶段串成一个脚本：读入 → 清洗 → 聚合 → 画图 → 写出结论。

**为什么重要**：脚本要能从空环境一键运行，不能依赖手动改过的单元格。

**易错点**：图表没有标题、单位和样本量，读者无法判断结论是否可信。

**可执行练习**：计算 `sex` 与 `income` 的交叉表，分别给出数量和行百分比，避免只看百分比造成误判。

## 可执行练习

以 UCI Adult 数据集为例（48,842 行，14 个特征，收入标签为 `>50K` 与 `<=50K`）：

1. 下载 `adult.data`，用 `header=None` 读入，按官方变量说明补列名。
2. 把 `?` 识别为缺失值，统计每列缺失比例；不要直接删除超过 30% 缺失的列，先说明原因。
3. 清洗收入标签：去掉首尾空格和末尾句点，确认只剩两个取值。
4. 计算不同 `education` 人群的高收入比例，按比例降序排列，保留样本量小于 30 的组并标注“样本不足”。
5. 计算 `sex` 与 `income` 的交叉表，分别给出数量和行百分比，避免只看百分比造成误判。
6. 画一张横向条形图，只展示样本量前 8 的学历组，并在图注写明数据来源与样本量。
7. 把清洗后的数据导出为 `adult_clean.csv`，再写一个 `README` 说明每一步处理规则。

验收标准：换一台电脑，按 README 能跑出同样的图和数字。

## 常见误区

- 在切片上直接赋值，触发 `SettingWithCopyWarning`；需要修改时用 `.copy()` 或在原表上操作。
- 用 `merge` 前不检查键的唯一性，导致一对多连接后行数暴涨，汇总指标全部偏大。
- 把缺失值填成 0 却不说明业务含义；收入和工时填 0 会直接改变均值。
- 用 `astype(int)` 转换含缺失的浮点列，直接报错；应先决定填充还是保留缺失。
- 图表没有标题、单位和样本量，读者无法判断结论是否可信。
- 把 Notebook 里的中间状态当成结果，换环境后无法复现。

## 参考链接

- pandas 用户指南：https://pandas.pydata.org/docs/user_guide/index.html
- pandas 10 分钟入门：https://pandas.pydata.org/docs/user_guide/10min.html
- matplotlib 快速入门：https://matplotlib.org/stable/users/explain/quick_start.html
- Kaggle pandas 公开微课程：https://www.kaggle.com/learn/pandas
- UCI Adult 数据集说明：https://archive.ics.uci.edu/dataset/2/adult
