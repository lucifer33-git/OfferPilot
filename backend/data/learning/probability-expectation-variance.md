---
id: probability-expectation-variance
title: 数字特征：期望、方差、协方差与相关系数
category: 概率论与数理统计
tags:
  - 概率论
  - 数学期望
  - 方差
  - 相关系数
audience:
  - 应届
  - 实习
level: INTERMEDIATE
minutes: 70
status: PUBLISHED
sort_weight: 30
---

# 数字特征：期望、方差、协方差与相关系数

## 这篇解决什么问题

期望和方差的计算公式不难，但性质用错很常见：$D(aX+b)=aD(X)$（漏平方）、$E(XY)=E(X)E(Y)$ 无条件使用、相关系数为 0 就断言独立。这篇把定义、性质、常见分布的数字特征和协方差公式集中整理。

前置知识：一维、二维随机变量的分布；定积分；求和。

## 知识点讲解

### 1. 数学期望

离散型：$E(X)=\sum x_kp_k$；连续型：$E(X)=\int_{-\infty}^{+\infty}xf(x)dx$。

随机变量函数的期望：

$$E(g(X))=\sum g(x_k)p_k\quad\text{或}\quad\int g(x)f(x)dx.$$

性质：$E(aX+b)=aE(X)+b$；$E(X+Y)=E(X)+E(Y)$ 对任意 $X,Y$ 成立（不要求独立）；若 $X,Y$ 独立，则 $E(XY)=E(X)E(Y)$。反过来，$E(XY)=E(X)E(Y)$ 不能推出独立。

### 2. 方差

$$D(X)=E(X^2)-[E(X)]^2.$$

性质：$D(aX+b)=a^2D(X)$；$D(X+Y)=D(X)+D(Y)+2\operatorname{Cov}(X,Y)$；独立时 $D(X+Y)=D(X)+D(Y)$。

标准差 $\sigma_X=\sqrt{D(X)}$。

### 3. 协方差与相关系数

$$\operatorname{Cov}(X,Y)=E(XY)-E(X)E(Y),$$

$$\rho_{XY}=\frac{\operatorname{Cov}(X,Y)}{\sqrt{D(X)D(Y)}}.$$

性质：$|\rho_{XY}|\le1$；$|\rho|=1$ 当且仅当 $Y$ 与 $X$ 以概率 1 成线性关系；$\rho=0$ 称不相关。

注意：不相关只说明没有线性关系，不一定独立；二维正态分布中不相关与独立等价。

### 4. 常见分布的数字特征

| 分布 | 期望 | 方差 |
|---|---|---|
| $B(n,p)$ | $np$ | $np(1-p)$ |
| $P(\lambda)$ | $\lambda$ | $\lambda$ |
| $U(a,b)$ | $\frac{a+b}{2}$ | $\frac{(b-a)^2}{12}$ |
| $E(\lambda)$ | $\frac1\lambda$ | $\frac1{\lambda^2}$ |
| $N(\mu,\sigma^2)$ | $\mu$ | $\sigma^2$ |

### 5. 切比雪夫不等式

$$P(|X-E(X)|\ge\varepsilon)\le\frac{D(X)}{\varepsilon^2}.$$

用于在只知道期望和方差时估计概率上界，不要求分布类型。

### 6. 常见误区

- $D(2X)=2D(X)$，正确应为 $4D(X)$。
- 不独立时仍用 $D(X+Y)=D(X)+D(Y)$。
- 由 $\rho=0$ 推出独立。
- 计算 $E(X^2)$ 时误写成 $[E(X)]^2$。

## 例题

### 例题 1

设 $X$ 的分布律为 $P(X=0)=0.2$，$P(X=1)=0.5$，$P(X=2)=0.3$，求 $E(X)$ 与 $D(X)$。

**解**：

$$E(X)=0\times0.2+1\times0.5+2\times0.3=1.1.$$
$$E(X^2)=0^2\times0.2+1^2\times0.5+2^2\times0.3=1.7.$$
$$D(X)=1.7-1.1^2=1.7-1.21=0.49.$$

### 例题 2

设 $X\sim B(10,0.3)$，求 $E(X)$、$D(X)$ 与 $E(2X+3)$。

**解**：$E(X)=np=3$，$D(X)=np(1-p)=2.1$，$E(2X+3)=2\times3+3=9$。

### 例题 3

已知 $E(X)=1$，$E(Y)=2$，$D(X)=4$，$D(Y)=9$，$\operatorname{Cov}(X,Y)=3$，求相关系数 $\rho_{XY}$。

**解**：

$$\rho_{XY}=\frac{3}{\sqrt{4}\cdot\sqrt{9}}=\frac{3}{2\times3}=0.5.$$

## 练习

1. 设 $X\sim U(0,4)$，求 $E(X)$ 与 $D(X)$。
2. 设 $X\sim E(2)$，求 $E(X)$ 与 $D(X)$。
3. 设 $E(X)=2$，$D(X)=3$，求 $E(3X+1)$ 与 $D(3X+1)$。
4. 设 $X,Y$ 独立，$D(X)=2$，$D(Y)=5$，求 $D(X-Y)$。
5. 用切比雪夫不等式估计 $P(|X-\mu|\ge3\sigma)$ 的上界。

### 答案解析

1. $E(X)=\frac{0+4}{2}=2$，$D(X)=\frac{(4-0)^2}{12}=\frac43$。
2. $E(X)=\frac1\lambda=0.5$，$D(X)=\frac1{\lambda^2}=0.25$。
3. $E(3X+1)=3\times2+1=7$，$D(3X+1)=9D(X)=27$。
4. 独立时 $D(X-Y)=D(X)+D(Y)=7$。
5. 取 $\varepsilon=3\sigma$，$P\le\frac{\sigma^2}{9\sigma^2}=\frac19$。
