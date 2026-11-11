---
id: calculus-series
title: 无穷级数：正项判别、交错级数与幂级数
category: 高等数学
tags:
  - 高等数学
  - 无穷级数
  - 幂级数
  - 收敛半径
audience:
  - 应届
  - 实习
level: ADVANCED
minutes: 90
status: PUBLISHED
sort_weight: 43
---

# 无穷级数：正项判别、交错级数与幂级数

## 这篇解决什么问题

级数题目的核心是“判收敛”和“求收敛域”，而这两件事有不同的工具。这篇按级数类型给出判别流程：正项级数用比较/比值/根值，交错级数用莱布尼茨，幂级数先求收敛半径再单独检查端点。

前置知识：数列极限；p 级数；绝对值的概念。

## 知识点讲解

### 1. 收敛的必要条件

若 $\sum a_n$ 收敛，则 $a_n\to0$。逆命题不成立：$\sum\frac1n$ 的通项趋于 0，但级数发散。因此 $a_n\not\to0$ 可直接判定发散。

### 2. 正项级数判别法

| 方法 | 条件与结论 |
|---|---|
| 比较判别 | $0\le a_n\le b_n$，$\sum b_n$ 收敛则 $\sum a_n$ 收敛；$\sum a_n$ 发散则 $\sum b_n$ 发散 |
| 极限比较 | $\lim\frac{a_n}{b_n}=c\in(0,\infty)$，两者同敛散 |
| 比值判别 | $\lim\frac{a_{n+1}}{a_n}=\rho$；$\rho<1$ 收敛，$\rho>1$ 发散，$\rho=1$ 失效 |
| 根值判别 | $\lim\sqrt[n]{a_n}=\rho$，结论同上 |
| p 级数 | $\sum\frac{1}{n^p}$ 当 $p>1$ 收敛，$p\le1$ 发散 |

### 3. 交错级数与绝对收敛

交错级数 $\sum(-1)^{n-1}a_n$（$a_n>0$）若满足 $a_n$ 单调递减且 $a_n\to0$，则收敛（莱布尼茨判别法）。

- 绝对收敛：$\sum|a_n|$ 收敛。
- 条件收敛：$\sum a_n$ 收敛但 $\sum|a_n|$ 发散。

绝对收敛必收敛；条件收敛的级数不能随意重排。

### 4. 幂级数

$\sum a_n(x-x_0)^n$ 的收敛半径

$$R=\lim_{n\to\infty}\left|\frac{a_n}{a_{n+1}}\right|,$$

在 $|x-x_0|<R$ 内绝对收敛，$|x-x_0|>R$ 发散，端点 $|x-x_0|=R$ 需代入单独判断。

### 5. 幂级数求和

在收敛区间内可逐项求导与逐项积分，且收敛半径不变。

常用展开：

$$\frac{1}{1-x}=\sum_{n=0}^\infty x^n\ (|x|<1),\qquad e^x=\sum_{n=0}^\infty\frac{x^n}{n!},$$
$$\ln(1+x)=\sum_{n=1}^\infty\frac{(-1)^{n-1}}{n}x^n\ (-1<x\le1).$$

### 6. 常见误区

- 用 $a_n\to0$ 判定收敛。
- 比值判别得 $\rho=1$ 后仍下结论。
- 求幂级数收敛域时漏检端点。
- 逐项求导后忘记重新检查端点（端点敛散性可能改变）。

## 例题

### 例题 1

判断 $\displaystyle\sum_{n=1}^\infty\frac{1}{n^2}$ 的敛散性。

**解**：这是 $p=2>1$ 的 p 级数，收敛。

### 例题 2

求 $\displaystyle\sum_{n=1}^\infty\frac{x^n}{n}$ 的收敛域。

**解**：$a_n=\frac1n$，$R=\lim\left|\frac{a_n}{a_{n+1}}\right|=\lim\frac{n+1}{n}=1$。

端点：$x=1$ 时为调和级数 $\sum\frac1n$，发散；$x=-1$ 时为 $\sum\frac{(-1)^n}{n}$，满足莱布尼茨条件，收敛。故收敛域为 $[-1,1)$。

### 例题 3

求 $\displaystyle\sum_{n=1}^\infty nx^{n-1}$ 在 $|x|<1$ 内的和函数。

**解**：由 $\sum_{n=0}^\infty x^n=\frac{1}{1-x}$，两边逐项求导：

$$\sum_{n=1}^\infty nx^{n-1}=\frac{1}{(1-x)^2},\qquad |x|<1.$$

## 练习

1. 判断 $\displaystyle\sum_{n=1}^\infty\frac{n}{2^n}$ 的敛散性。
2. 判断 $\displaystyle\sum_{n=1}^\infty\frac{(-1)^n}{n}$ 是绝对收敛还是条件收敛。
3. 求 $\displaystyle\sum_{n=0}^\infty\frac{x^n}{n!}$ 的收敛域与和函数。
4. 判断 $\displaystyle\sum_{n=2}^\infty\frac{1}{n\ln n}$ 的敛散性。
5. 求 $\displaystyle\sum_{n=1}^\infty\frac{x^n}{n+1}$ 的收敛域。

### 答案解析

1. 用比值判别：$\frac{a_{n+1}}{a_n}=\frac{n+1}{2^{n+1}}\cdot\frac{2^n}{n}=\frac{n+1}{2n}\to\frac12<1$，收敛。
2. 取绝对值得调和级数 $\sum\frac1n$ 发散，但原级数满足莱布尼茨条件收敛，故为条件收敛。
3. 比值 $\frac{a_{n+1}}{a_n}=\frac{1}{n+1}\to0$，收敛半径 $R=\infty$，收敛域为 $(-\infty,+\infty)$，和函数为 $e^x$。
4. 用积分判别法：$\int_2^\infty\frac{dx}{x\ln x}=\lim_{b\to\infty}\ln\ln b-\ln\ln2=+\infty$，发散。
5. $R=1$。$x=1$ 时 $\sum\frac{1}{n+1}$ 发散；$x=-1$ 时 $\sum\frac{(-1)^n}{n+1}$ 满足莱布尼茨条件收敛。收敛域为 $[-1,1)$。
