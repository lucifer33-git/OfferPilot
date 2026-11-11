---
id: linear-algebra-eigenvalues
title: 特征值与特征向量：定义、性质与计算
category: 线性代数
tags:
  - 线性代数
  - 特征值
  - 特征向量
  - 特征多项式
audience:
  - 应届
  - 实习
level: INTERMEDIATE
minutes: 75
status: PUBLISHED
sort_weight: 37
---

# 特征值与特征向量：定义、性质与计算

## 这篇解决什么问题

特征值的计算步骤固定，但容易在解特征多项式时算错，或忘记特征向量不能是零向量。这篇给出 $|\lambda E-A|=0$ 的完整流程，并把“和等于迹、积等于行列式”等性质用于快速校验和反求参数。

前置知识：行列式计算；齐次线性方程组；矩阵乘法。

## 知识点讲解

### 1. 定义

设 $A$ 为 $n$ 阶矩阵，若存在数 $\lambda$ 和非零向量 $v$ 使

$$Av=\lambda v,$$

则 $\lambda$ 是 $A$ 的特征值，$v$ 是对应于 $\lambda$ 的特征向量。特征向量必须非零，$\lambda$ 可以是 0。

### 2. 特征方程

$$|\lambda E-A|=0.$$

这是关于 $\lambda$ 的 $n$ 次方程，称为特征多项式。解出的根即特征值；把每个特征值代回 $(\lambda E-A)v=0$ 求非零解，得到特征向量。

### 3. 核心性质

1. $\sum_{i=1}^n\lambda_i=\operatorname{tr}(A)$（迹，主对角线元素之和）。
2. $\prod_{i=1}^n\lambda_i=|A|$。
3. 不同特征值对应的特征向量线性无关。
4. 若 $Av=\lambda v$，则 $A^kv=\lambda^kv$，$A^{-1}v=\frac1\lambda v$（$\lambda\ne0$），$f(A)v=f(\lambda)v$。
5. 三角矩阵的特征值就是对角线元素。
6. 特征值的重数（代数重数）不小于对应特征向量的最大线性无关个数（几何重数）。

### 4. 计算流程

1. 写出 $\lambda E-A$；
2. 计算行列式，得到特征多项式；
3. 因式分解求根；
4. 对每个特征值解 $(\lambda E-A)v=0$，写出基础解系；
5. 用迹与行列式校验结果。

### 5. 常见误区

- 把零向量当作特征向量。
- 解特征向量时只写出一个解，漏掉基础解系的其余向量。
- 特征多项式展开符号出错，尤其是 $|\lambda E-A|$ 与 $|A-\lambda E|$ 的差别（相差 $(-1)^n$）。
- 认为所有矩阵都有 $n$ 个不同的特征值。

## 例题

### 例题 1

求 $A=\begin{pmatrix}2&1\\1&2\end{pmatrix}$ 的特征值与特征向量。

**解**：

$$|\lambda E-A|=\begin{vmatrix}\lambda-2&-1\\-1&\lambda-2\end{vmatrix}=(\lambda-2)^2-1=(\lambda-1)(\lambda-3).$$

特征值为 $\lambda_1=1$，$\lambda_2=3$。

$\lambda=1$ 时解 $(E-A)v=0$，即 $-v_1-v_2=0$，取 $v=(1,-1)^T$。
$\lambda=3$ 时解 $(3E-A)v=0$，即 $v_1-v_2=0$，取 $v=(1,1)^T$。

校验：$\lambda_1+\lambda_2=4=\operatorname{tr}(A)$，$\lambda_1\lambda_2=3=|A|$。

### 例题 2

求 $A=\begin{pmatrix}3&1\\0&2\end{pmatrix}$ 的特征值。

**解**：$A$ 是上三角矩阵，特征值为主对角线元素：$\lambda_1=3$，$\lambda_2=2$。

### 例题 3

设三阶矩阵 $A$ 的特征值为 $1,2,3$，求 $|A|$、$\operatorname{tr}(A)$ 与 $|A^2-2A+E|$。

**解**：$|A|=1\cdot2\cdot3=6$，$\operatorname{tr}(A)=1+2+3=6$。$A^2-2A+E$ 的特征值为 $\lambda^2-2\lambda+1=(\lambda-1)^2$，即 $0,1,4$，故行列式为 $0\cdot1\cdot4=0$。

## 练习

1. 求 $A=\begin{pmatrix}1&2\\2&1\end{pmatrix}$ 的特征值。
2. 求 $A=\begin{pmatrix}1&0&0\\0&2&0\\0&0&3\end{pmatrix}$ 的特征值。
3. 若 $A^2=A$，证明 $A$ 的特征值只能是 0 或 1。
4. 设二阶矩阵 $A$ 的特征值为 2 和 5，求 $\operatorname{tr}(A)$ 与 $|A|$。
5. 判断：特征向量可以是零向量。

### 答案解析

1. $|\lambda E-A|=(\lambda-1)^2-4=(\lambda-3)(\lambda+1)$，特征值为 $3,-1$。
2. 对角矩阵的特征值就是对角线元素：$1,2,3$。
3. 设 $Av=\lambda v$（$v\ne0$），则 $A^2v=\lambda^2v$。由 $A^2=A$ 得 $\lambda^2v=\lambda v$，即 $(\lambda^2-\lambda)v=0$，故 $\lambda^2-\lambda=0$，$\lambda=0$ 或 $1$。
4. $\operatorname{tr}(A)=2+5=7$，$|A|=2\cdot5=10$。
5. 错误。特征向量按定义必须是非零向量。
