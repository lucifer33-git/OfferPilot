---
id: data-structures
title: 数据结构与算法：面试最小闭环
category: 计算机类
tags:
  - 算法
  - 数据结构
  - 面试
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 120
status: PUBLISHED
sort_weight: 80
---

# 数据结构与算法：面试最小闭环

不追求刷题数量，先把“能分析复杂度、能写对边界”这条链路建立起来。

## 学习目标

- 说清常见结构（数组、链表、栈队列、哈希表、树、图）的适用场景；
- 能写出时间复杂度与空间复杂度分析；
- 每类题型至少独立完成 2 道，并能口述思路。

## 建议路径

1. **复杂度**：大 O 记号、均摊分析、递归树。
2. **数组与双指针**：二分、滑动窗口、前缀和。
3. **哈希表**：计数、去重、两数之和类问题。
4. **栈与队列**：括号匹配、单调栈、BFS。
5. **树与递归**：遍历、层序、二叉搜索树性质。
6. **图与并查集**：连通性、最短路的基本模型。

## 训练方法

- 每题先写 3 行思路：输入、目标、约束；
- 手写 2 个边界用例再编码；
- 写完后复述复杂度，并检查是否有多余的嵌套循环。

## 示例：滑动窗口模板

```python
def longest_window(nums, limit):
    left = 0
    total = 0
    best = 0
    for right, value in enumerate(nums):
        total += value
        while total > limit:
            total -= nums[left]
            left += 1
        best = max(best, right - left + 1)
    return best
```

## 自检问题

- 为什么哈希表平均是 O(1)，最坏会退化？
- 递归写法什么时候必须改成迭代？
- 二分查找的循环条件 `left <= right` 与 `left < right` 如何选择？
