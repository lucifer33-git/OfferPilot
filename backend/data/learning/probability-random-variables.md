---
id: probability-random-variables
title: 随机变量及其分布：分布函数、密度与正态标准化
category: 概率论与数理统计
tags:
  - 概率论
  - 随机变量
  - 正态分布
  - 分布函数
audience:
  - 应届
  - 实习
level: INTERMEDIATE
minutes: 75
status: PUBLISHED
sort_weight: 32
---

# 随机变量及其分布：分布函数、密度与正态标准化

## 这篇解决什么问题

分布函数、分布律、概率密度三者之间的关系容易混：连续型随机变量在某一点的概率为 0，但密度在该点可以不为 0；已知密度求常数时忘记归一化条件。这篇把离散型与连续型的描述方式对齐，并给出正态标准化的固定步骤。

前置知识：定积分；概率的公理化定义；常见函数图像。

## 知识点讲解

### 1. 分布函数

$$F(x)=P(X\le x).$$

性质：单调不减；$F(-\infty)=0$，$F(+\infty)=1$；右连续。对任意 $a<b$，

$$P(a<X\le b)=F(b)-F(a).$$

### 2. 离散型随机变量

分布律 $P(X=x_k)=p_k$，满足 $p_k\ge0$，$\sum p_k=1$。常见分布：

| 分布 | 分布律 | 期望 | 方差 |
|---|---|---|---|
| 0-1 分布 | $P(X=1)=p$ | $p$ | $p(1-p)$ |
| 二项分布 $B(n,p)$ | $\binom{n}{k}p^k(1-p)^{n-k}$ | $np$ | $np(1-p)$ |
| 泊松分布 $P(\lambda)$ | $\frac{\lambda^k}{k!}e^{-\lambda}$ | $\lambda$ | $\lambda$ |
| 几何分布 | $(1-p)^{k-1}p$ | $\frac1p$ | $\frac{1-p}{p^2}$ |

### 3. 连续型随机变量

存在密度 $f(x)\ge0$，使 $F(x)=\int_{-\infty}^{x}f(t)dt$。密度满足

$$\int_{-\infty}^{+\infty}f(x)dx=1,$$

且 $P(a<X<b)=\int_a^bf(x)dx$。连续型随机变量在任意单点的概率为 0。

常见分布：

- 均匀分布 $U(a,b)$：$f=\frac{1}{b-a}$，$a<x<b$。
- 指数分布 $E(\lambda)$：$f=\lambda e^{-\lambda x}$，$x>0$。
- 正态分布 $N(\mu,\sigma^2)$：$f=\frac{1}{\sqrt{2\pi}\sigma}e^{-\frac{(x-\mu)^2}{2\sigma^2}}$。

### 4. 正态标准化

若 $X\sim N(\mu,\sigma^2)$，则 $Z=\frac{X-\mu}{\sigma}\sim N(0,1)$，

$$P(a<X<b)=\Phi\left(\frac{b-\mu}{\sigma}\right)-\Phi\left(\frac{a-\mu}{\sigma}\right),$$

其中 $\Phi$ 是标准正态分布函数，满足 $\Phi(-z)=1-\Phi(z)$。

### 5. 常见误区

- 认为连续型随机变量 $P(X=x_0)=f(x_0)$。
- 求密度中的常数时忘记令积分为 1。
- 正态标准化时除以方差而不是标准差。
- 用 $F(b)-F(a)$ 计算 $P(a<X<b)$ 时忽略端点无影响（连续型可忽略，离散型不可）。

## 例题

### 例题 1

设 $X\sim P(3)$，求 $P(X=0)$ 与 $P(X\ge1)$。

**解**：

$$P(X=0)=\frac{3^0}{0!}e^{-3}=e^{-3}\approx0.0498,$$
$$P(X\ge1)=1-P(X=0)=1-e^{-3}\approx0.9502.$$

### 例题 2

设 $X\sim N(2,9)$，求 $P(1<X<5)$（已知 $\Phi(1)=0.8413$，$\Phi(0.333)\approx0.6304$）。

**解**：$\sigma=3$，标准化：

$$P(1<X<5)=P\left(\frac{1-2}{3}<Z<\frac{5-2}{3}\right)=\Phi(1)-\Phi(-0.333).$$

由 $\Phi(-0.333)=1-\Phi(0.333)=0.3696$，故

$$P\approx0.8413-0.3696=0.4717.$$

### 例题 3

设连续型随机变量 $X$ 的密度为 $f(x)=\begin{cases}cx,&0<x<2,\\0,&\text{其他},\end{cases}$ 求 $c$ 与 $P(X>1)$。

**解**：由归一化条件

$$\int_0^2cx\,dx=2c=1\Rightarrow c=\frac12.$$

$$P(X>1)=\int_1^2\frac{x}{2}dx=\frac{4-1}{4}=\frac34.$$

## 练习

1. 设 $X\sim B(10,0.3)$，求 $E(X)$ 与 $D(X)$。
2. 设 $X\sim U(0,5)$，求 $P(X>3)$。
3. 设 $X\sim E(2)$，求 $P(X>1)$。
4. 设 $X\sim N(\mu,\sigma^2)$，求 $P(X<\mu)$。
5. 设 $X$ 的密度为 $f(x)=ax^2$（$0<x<1$），求 $a$ 与 $P(X<0.5)$。

### 答案解析

1. $E(X)=np=3$，$D(X)=np(1-p)=10\times0.3\times0.7=2.1$。
2. 均匀分布密度为 $\frac15$，$P(X>3)=\frac{5-3}{5}=\frac25$。
3. $P(X>1)=\int_1^\infty2e^{-2x}dx=e^{-2}\approx0.1353$。
4. 正态分布关于 $\mu$ 对称，$P(X<\mu)=\frac12$。
5. 由 $\int_0^1ax^2dx=\frac a3=1$ 得 $a=3$；$P(X<0.5)=\int_0^{0.5}3x^2dx=0.125$。
