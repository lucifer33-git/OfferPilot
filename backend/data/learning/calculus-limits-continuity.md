---
id: calculus-limits-continuity
title: 极限与连续：等价无穷小、洛必达与间断点
category: 高等数学
tags:
  - 高等数学
  - 极限
  - 等价无穷小
  - 连续
audience:
  - 应届
  - 实习
level: BEGINNER
minutes: 70
status: PUBLISHED
sort_weight: 50
---

# 极限与连续：等价无穷小、洛必达与间断点

## 这篇解决什么问题

极限计算错的常见原因不是不会公式，而是滥用等价无穷小（在加减中直接替换）、洛必达用在不满足条件的式子上、以及判断连续性时漏掉左右极限。这篇给出可执行的判断顺序和常用等价无穷小表。

前置知识：三角函数、指数与对数函数图像；因式分解；数列极限的直观概念。

## 知识点讲解

### 1. 极限存在的充要条件

函数在 $x_0$ 处极限存在，当且仅当左极限与右极限都存在且相等：

$$\lim_{x\to x_0^-}f(x)=\lim_{x\to x_0^+}f(x)=A.$$

分段函数在分界点必须分别算左右极限。

### 2. 等价无穷小（$x\to 0$）

| 函数 | 等价形式 |
|---|---|
| $\sin x,\ \tan x,\ \arcsin x,\ \arctan x$ | $x$ |
| $\ln(1+x)$ | $x$ |
| $e^x-1$ | $x$ |
| $a^x-1$ | $x\ln a$ |
| $1-\cos x$ | $\dfrac{x^2}{2}$ |
| $(1+x)^\alpha-1$ | $\alpha x$ |

使用边界：等价无穷小替换只适用于**乘除**。在加减中直接替换可能改变主部，例如 $\tan x-\sin x$ 中两项都等价于 $x$，相减得 0，但真实结果是 $x^3/2$。正确做法是先通分或提取公因子，把差化成乘积。

### 3. 两个重要极限

$$\lim_{x\to 0}\frac{\sin x}{x}=1,\qquad \lim_{x\to\infty}\left(1+\frac1x\right)^x=e.$$

$1^\infty$ 型统一处理：若 $u(x)\to 0$，则 $(1+u)^{1/u}\to e$。计算 $\left(1+\frac{a}{x}\right)^{bx}$ 时，先写成 $\left[\left(1+\frac{a}{x}\right)^{x/a}\right]^{ab}$，极限为 $e^{ab}$。

### 4. 洛必达法则

仅适用于 $\frac{0}{0}$ 或 $\frac{\infty}{\infty}$ 型，且要求分子分母在去心邻域内可导、分母导数不为零、$\lim \frac{f'}{g'}$ 存在（或为无穷）。三个常见错误：

1. 不是未定式却求导；
2. 求导后极限振荡不存在，就断言原极限不存在（如 $\lim_{x\to\infty}\frac{\sin x}{x}$，原极限为 0）；
3. 多次求导后忘记检查每一步仍是未定式。

### 5. 连续与间断点

$f$ 在 $x_0$ 连续定义为 $\lim_{x\to x_0}f(x)=f(x_0)$，需要三件事同时成立：$f(x_0)$ 有定义、极限存在、二者相等。

间断点分类：

- 第一类：左右极限都存在。相等但不等函数值 → 可去间断点；不相等 → 跳跃间断点。
- 第二类：左右极限至少一个不存在。常见为无穷间断点（如 $1/x$ 在 0）和振荡间断点（如 $\sin(1/x)$ 在 0）。

### 6. 闭区间连续函数的性质

有界性、最值定理、介值定理、零点定理。零点定理是证明方程有根的标准工具：若 $f$ 在 $[a,b]$ 连续且 $f(a)f(b)<0$，则存在 $\xi\in(a,b)$ 使 $f(\xi)=0$。

## 例题

### 例题 1

求 $\displaystyle\lim_{x\to 0}\frac{1-\cos x}{x\sin x}$。

**解**：$1-\cos x\sim \frac{x^2}{2}$，$\sin x\sim x$，分母 $x\sin x\sim x^2$（乘法可替换），所以

$$\lim_{x\to 0}\frac{1-\cos x}{x\sin x}=\frac{x^2/2}{x^2}=\frac12.$$

### 例题 2

求 $\displaystyle\lim_{x\to\infty}\left(1-\frac{2}{x}\right)^{3x}$。

**解**：令 $u=-\frac{2}{x}\to 0$，则

$$\left(1-\frac{2}{x}\right)^{3x}=\left[\left(1-\frac{2}{x}\right)^{-x/2}\right]^{-6}\to e^{-6}.$$

### 例题 3

设 $f(x)=\begin{cases}\dfrac{e^{ax}-1}{x}, & x\ne 0,\\ 3, & x=0,\end{cases}$ 在 $x=0$ 连续，求 $a$。

**解**：$x\to 0$ 时 $e^{ax}-1\sim ax$，故 $\lim_{x\to 0}f(x)=a$。连续要求极限等于函数值，即 $a=3$。

## 练习

1. 求 $\displaystyle\lim_{x\to 0}\frac{\tan x-\sin x}{x^3}$。
2. 求 $\displaystyle\lim_{x\to\infty}\left(1+\frac{2}{x}\right)^{x}$。
3. 求 $f(x)=\dfrac{x^2-1}{x^2-3x+2}$ 的间断点并分类。
4. 证明方程 $x^3-4x+1=0$ 在 $(0,1)$ 内至少有一个根。

### 答案解析

1. $\tan x-\sin x=\sin x\left(\frac{1}{\cos x}-1\right)=\sin x\cdot\frac{1-\cos x}{\cos x}\sim x\cdot\frac{x^2}{2}=\frac{x^3}{2}$，故极限为 $\frac12$。直接在减法中把 $\tan x$、$\sin x$ 都替换成 $x$ 会得到 0，是错误做法。
2. $\left(1+\frac{2}{x}\right)^x=\left[\left(1+\frac{2}{x}\right)^{x/2}\right]^2\to e^2$。
3. 分母 $(x-1)(x-2)$。$x=1$ 时 $\lim f(x)=\lim\frac{x+1}{x-2}=-2$，极限存在但函数无定义，为可去间断点；$x=2$ 时极限为无穷，为第二类无穷间断点。
4. $f(0)=1>0$，$f(1)=1-4+1=-2<0$，$f$ 在 $[0,1]$ 连续，由零点定理存在 $\xi\in(0,1)$ 使 $f(\xi)=0$。
