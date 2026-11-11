---
id: calculus-indefinite-integrals
title: 不定积分：换元、分部与三角代换
category: 高等数学
tags:
  - 高等数学
  - 不定积分
  - 换元积分
  - 分部积分
audience:
  - 应届
  - 实习
level: INTERMEDIATE
minutes: 80
status: PUBLISHED
sort_weight: 47
---

# 不定积分：换元、分部与三角代换

## 这篇解决什么问题

求不定积分没有统一算法，但选择方法是有限的：看被积函数里有没有“某函数的导数”，有就凑微分；有根式就用三角代换或根式代换；有多项式乘指数/三角，用分部积分。这篇把方法选择整理成一张决策表，并给出完整的计算步骤。

前置知识：基本求导公式（反着就是积分表）；三角恒等式；换元思想。

## 知识点讲解

### 1. 原函数与不定积分

若 $F'(x)=f(x)$，则 $F$ 是 $f$ 的一个原函数，$\int f(x)\,dx=F(x)+C$。连续函数必有原函数。不定积分的结果必须带常数 $C$，这是最常见的丢分点。

基本积分表（逆用求导公式）：

$$\int x^\alpha dx=\frac{x^{\alpha+1}}{\alpha+1}+C\ (\alpha\ne-1),\quad \int\frac{dx}{x}=\ln|x|+C,$$
$$\int e^x dx=e^x+C,\quad \int\sin x\,dx=-\cos x+C,\quad \int\frac{dx}{1+x^2}=\arctan x+C.$$

### 2. 第一类换元（凑微分）

$$\int f(\varphi(x))\varphi'(x)\,dx=\int f(u)\,du,\quad u=\varphi(x).$$

关键是看出 $\varphi'(x)dx=d\varphi(x)$。例：$\int x e^{x^2}dx=\frac12\int e^{x^2}d(x^2)=\frac12e^{x^2}+C$。

常用凑法：$x\,dx=\frac12d(x^2)$；$\frac{dx}{x}=d(\ln x)$；$\frac{dx}{\sqrt x}=2d(\sqrt x)$。

### 3. 第二类换元

- 含 $\sqrt{a^2-x^2}$：令 $x=a\sin t$，$dx=a\cos t\,dt$。
- 含 $\sqrt{a^2+x^2}$：令 $x=a\tan t$，$dx=a\sec^2t\,dt$。
- 含 $\sqrt{x^2-a^2}$：令 $x=a\sec t$。

代换后要回代：由 $x=a\sin t$ 得 $t=\arcsin\frac{x}{a}$，并画直角三角形把 $\sin t,\cos t,\tan t$ 换回 $x$。

### 4. 分部积分

$$\int u\,dv=uv-\int v\,du.$$

选择 $u$ 的常见顺序：反三角、对数、幂函数、三角、指数（越靠前越优先当 $u$）。例：$\int x e^x dx$ 取 $u=x$，$dv=e^x dx$，得 $xe^x-e^x+C$。

需要两次分部才能回到原积分的循环型：$\int e^x\sin x\,dx$，两次后移到等式左边解出。

### 5. 有理函数

先做多项式除法（假分式），再部分分式分解。$\frac{1}{x(x-1)}=\frac{1}{x-1}-\frac{1}{x}$，逐项积分得到对数。

### 6. 常见误区

- 忘记 $+C$。
- 换元后仍用原变量，或漏乘 $dx$ 的换算因子。
- 三角代换后不回代，答案里留着 $t$。
- 分部积分选反 $u$ 与 $dv$，导致越积越复杂。

## 例题

### 例题 1

求 $\displaystyle\int x e^x\,dx$。

**解**：取 $u=x$，$dv=e^x dx$，则 $du=dx$，$v=e^x$，

$$\int x e^x dx=xe^x-\int e^x dx=xe^x-e^x+C.$$

### 例题 2

求 $\displaystyle\int\frac{dx}{x^2+4}$。

**解**：化为标准形式 $\int\frac{dx}{x^2+2^2}=\frac12\arctan\frac{x}{2}+C$。

### 例题 3

求 $\displaystyle\int\sqrt{1-x^2}\,dx$。

**解**：令 $x=\sin t$，$dx=\cos t\,dt$，则

$$\int\sqrt{1-x^2}dx=\int\cos^2t\,dt=\int\frac{1+\cos 2t}{2}dt=\frac t2+\frac{\sin 2t}{4}+C.$$

回代 $t=\arcsin x$，$\sin 2t=2x\sqrt{1-x^2}$，得

$$\frac12\arcsin x+\frac12x\sqrt{1-x^2}+C.$$

## 练习

1. 求 $\displaystyle\int\frac{x}{1+x^2}\,dx$。
2. 求 $\displaystyle\int\ln x\,dx$。
3. 求 $\displaystyle\int\frac{dx}{x^2-x}$。
4. 求 $\displaystyle\int\cos^3x\,dx$。
5. 求 $\displaystyle\int x\ln x\,dx$。

### 答案解析

1. $\frac12\ln(1+x^2)+C$。凑微分 $x\,dx=\frac12d(1+x^2)$。
2. 取 $u=\ln x$，$dv=dx$，得 $x\ln x-\int 1\,dx=x\ln x-x+C$。
3. $\frac{1}{x(x-1)}=\frac{1}{x-1}-\frac{1}{x}$，积分得 $\ln|x-1|-\ln|x|+C=\ln\left|\frac{x-1}{x}\right|+C$。
4. $\cos^3x=\cos x(1-\sin^2x)$，令 $u=\sin x$，得 $\sin x-\frac{\sin^3x}{3}+C$。
5. 取 $u=\ln x$，$dv=x\,dx$，则 $v=\frac{x^2}{2}$，得 $\frac{x^2}{2}\ln x-\int\frac{x}{2}dx=\frac{x^2}{2}\ln x-\frac{x^2}{4}+C$。
