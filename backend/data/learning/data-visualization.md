---
id: data-visualization
title: 数据可视化：从图表选择到结论表达
category: 计算机类
audience:
  - 实习
  - 应届
level: BEGINNER
minutes: 30
status: PUBLISHED
sort_weight: 75
tags:
  - 数据可视化
  - matplotlib
  - 图表设计
prerequisites:
  - 会用 pandas 做基础分组聚合
  - 了解坐标轴、比例与百分比
---

# 数据可视化：从图表选择到结论表达

## 这篇解决什么问题

同一份数据，换一种图表可能得出完全不同的印象。本文解决三个具体问题：什么数据该用什么图、怎样避免误导、怎样让图表直接支撑结论。工具以 matplotlib 为主，不依赖商业 BI 软件。

## 前置知识

- 能用 pandas 得到“分组—指标”形式的汇总表。
- 知道柱状图、折线图、散点图分别适合比较、趋势、关系。

## 分阶段学习路径

**阶段 1：图表选择（4 小时）**

先判断数据形态，再选图：

| 数据形态 | 首选 | 避免 |
|---|---|---|
| 单个分类变量的数量对比 | 横向条形图 | 3D 饼图 |
| 时间序列趋势 | 折线图 | 每根柱子都上色的柱状图 |
| 两个连续变量的关系 | 散点图 | 双 Y 轴折线 |
| 部分与整体 | 堆叠条形图或树图 | 超过 5 类的饼图 |
| 分布 | 直方图、箱线图 | 只画均值 |

分类较多时用横向条形图，标签更容易读；需要强调排名时先排序。

**阶段 2：matplotlib 实操（8 小时）**

掌握 `subplots`、`barh`、`plot`、`scatter`、`set_xlabel`、`set_title`、`legend`、`tight_layout`、`savefig`。中文字体设置见 Python 数据分析文档。每张图至少包含：标题、单位、数据来源与样本量。

```python
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.barh(labels, values, color="#4C78A8")
ax.set_xlabel("人数")
ax.set_title("样本按学历分布")
ax.grid(axis="x", alpha=0.3)
fig.tight_layout()
fig.savefig("chart.png", dpi=150, bbox_inches="tight")
```

**阶段 3：避免误导（6 小时）**

- 柱状图纵轴一般从 0 开始；截断纵轴会放大差异，必须明确标注。
- 折线图的时间间隔要等距，缺失月份不要直接连线掩盖断点。
- 百分比的分母要写在图注里；分类占比之和不为 100% 时不要用饼图。
- 颜色只用于区分，不用于装饰；同一报告内保持同一含义同一颜色。
- 双 Y 轴容易制造虚假相关，能不用就不用。

**阶段 4：结论表达（6 小时）**

图表标题写结论，不写“各城市数据”。例如“三线城市转化率低于均值 6 个百分点”，而不是“各城市转化率”。图下配一句话说明“所以呢”，再给出行动建议。报告顺序建议：结论 → 证据图 → 口径与局限。

## 可执行练习

1. 用同一份分组数据分别画饼图、条形图、堆叠条形图，请同学在 5 秒内说出最大值和最小值，记录哪种图最快被读懂。
2. 找一张网上流传的“截断纵轴”图表，指出它如何改变结论，并重画一张从 0 开始的版本。
3. 用 matplotlib 画一张带误差线的柱状图，误差线含义写进图注。
4. 把一张只有图没有结论的报告页改写成“结论标题 + 图 + 一句行动建议”。
5. 用色盲友好配色（如 ColorBrewer 的配色）重画一张 6 类别的图，检查灰度打印是否仍可区分。

## 常见误区

- 为了“好看”加阴影、渐变、3D 效果，反而降低可读性。
- 一张图塞进十几个系列，图例比图还长。
- 用饼图比较相近的百分比，肉眼无法分辨差异。
- 图表没有单位和样本量，读者不知道 1 代表 1 人还是 1 万人。
- 标题重复坐标轴信息，浪费最显眼的位置。

## 参考链接

- From Data to Viz 图表选择决策树：https://www.data-to-viz.com/
- matplotlib 快速入门：https://matplotlib.org/stable/users/explain/quick_start.html
- ColorBrewer 配色工具：https://colorbrewer2.org/
- pandas 绘图基础：https://pandas.pydata.org/docs/user_guide/visualization.html
