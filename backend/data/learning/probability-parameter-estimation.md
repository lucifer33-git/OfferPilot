---
id: probability-parameter-estimation
title: 参数估计：矩估计、最大似然与无偏性
category: 概率论与数理统计
tags:
  - 概率论
  - 参数估计
  - 最大似然估计
  - 无偏性
audience:
  - 应届
  - 实习
level: ADVANCED
minutes: 85
status: PUBLISHED
sort_weight: 28
---

# 参数估计：矩估计、最大似然与无偏性

## 这篇解决什么问题

矩估计和最大似然估计的步骤不同，但题干往往只说“求估计量”。这篇把两种方法的适用场景和完整推导固定下来，并说明如何判断无偏性、比较有效性，以及为什么均匀分布的最大似然估计不是无偏的。

前置知识：期望与方差；导数与极值；常见分布的密度。

## 知识点讲解

### 1. 矩估计

用样本矩替换总体矩：

- 一阶矩：$\hat\mu_1=\bar X$，令 $\bar X=E(X)$；
- 二阶矩：$\hat\mu_2=\frac1n\sum X_i^2$，令其等于 $E(X^2)$。

几个参数就列几个方程。矩估计不要求知道分布的具体形式，只要求矩存在。

### 2. 最大似然估计

步骤：

1. 写出似然函数 $L(\theta)=\prod_{i=1}^nf(x_i;\theta)$（离散型用分布律）；
2. 取对数 $\ln L=\sum\ln f(x_i;\theta)$；
3. 对 $\theta$ 求导并令为 0，解出 $\hat\theta$；
4. 检查边界情况（如均匀分布的上限参数）。

最大似然估计具有不变性：若 $\hat\theta$ 是 $\theta$ 的最大似然估计，则 $g(\hat\theta)$ 是 $g(\theta)$ 的最大似然估计。

### 3. 评价标准

- 无偏性：$E(\hat\theta)=\theta$。
- 有效性：两个无偏估计中方差较小者更有效。
- 一致性：$n\to\infty$ 时 $\hat\theta$ 依概率收敛于 $\theta$。

样本方差

$$S^2=\frac{1}{n-1}\sum_{i=1}^n(X_i-\bar X)^2$$

是总体方差的无偏估计；分母为 $n$ 的版本是有偏的。

### 4. 常见分布的估计结果

| 分布 | 矩估计 | 最大似然估计 |
|---|---|---|
| $B(1,p)$ | $\hat p=\bar X$ | $\hat p=\bar X$ |
| $P(\lambda)$ | $\hat\lambda=\bar X$ | $\hat\lambda=\bar X$ |
| $E(\lambda)$ | $\hat\lambda=\frac{1}{\bar X}$ | $\hat\lambda=\frac{1}{\bar X}$ |
| $U(0,\theta)$ | $\hat\theta=2\bar X$ | $\hat\theta=\max X_i$ |
| $N(\mu,\sigma^2)$ | $\hat\mu=\bar X$，$\hat\sigma^2=\frac1n\sum(X_i-\bar X)^2$ | 同左 |

### 5. 常见误区

- 似然函数忘记取乘积，或取对数后求导出错。
- 均匀分布的最大似然估计误写成 $2\bar X$（那是矩估计）。
- 判断无偏性时只看一个样本值，应计算期望。
- 认为最大似然估计一定无偏。

## 例题

### 例题 1

设总体 $X\sim E(\lambda)$，样本为 $x_1,\dots,x_n$，求 $\lambda$ 的最大似然估计。

**解**：密度为 $f(x;\lambda)=\lambda e^{-\lambda x}$（$x>0$），似然函数

$$L(\lambda)=\lambda^ne^{-\lambda\sum x_i}.$$

取对数：

$$\ln L=n\ln\lambda-\lambda\sum x_i.$$

求导并令为 0：$\frac{n}{\lambda}-\sum x_i=0$，得

$$\hat\lambda=\frac{n}{\sum x_i}=\frac{1}{\bar x}.$$

### 例题 2

设总体 $X\sim U(0,\theta)$，样本为 $1,2,3$，分别求 $\theta$ 的矩估计与最大似然估计。

**解**：矩估计：$E(X)=\frac{\theta}{2}$，令 $\frac{\theta}{2}=\bar x=2$，得 $\hat\theta=4$。

最大似然估计：似然函数在 $\theta\ge\max x_i=3$ 时为 $\theta^{-n}$，随 $\theta$ 增大而减小，故在 $\theta=3$ 处取最大，$\hat\theta=3$。

### 例题 3

判断样本方差 $S^2=\frac{1}{n-1}\sum(X_i-\bar X)^2$ 是否为总体方差的无偏估计。

**解**：可以证明 $E(S^2)=\sigma^2$，因此是无偏估计。若分母改为 $n$，则 $E\left(\frac1n\sum(X_i-\bar X)^2\right)=\frac{n-1}{n}\sigma^2$，偏低，是有偏估计。

## 练习

1. 设总体 $X\sim B(1,p)$，样本均值 $\bar x=0.6$，求 $p$ 的最大似然估计。
2. 设总体 $X\sim P(\lambda)$，样本为 $2,3,4$，求 $\lambda$ 的矩估计。
3. 两个无偏估计量的方差分别为 4 和 2，哪个更有效？
4. 设总体 $X\sim N(\mu,\sigma^2)$，$\sigma^2$ 已知，求 $\mu$ 的最大似然估计。
5. 设总体 $X\sim U(0,\theta)$，样本最大值为 5，求 $\theta$ 的最大似然估计，并判断它是否无偏。

### 答案解析

1. $\hat p=\bar x=0.6$。
2. $\hat\lambda=\bar x=3$。
3. 方差为 2 的更有效。无偏估计中方差越小越有效。
4. 对数似然对 $\mu$ 求导得 $\frac{1}{\sigma^2}\sum(x_i-\mu)=0$，故 $\hat\mu=\bar x$。
5. $\hat\theta=\max x_i=5$。由于 $E(\max X_i)=\frac{n}{n+1}\theta\ne\theta$，它是有偏的；无偏修正为 $\frac{n+1}{n}\max X_i$。
