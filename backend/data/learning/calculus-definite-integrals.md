---
id: calculus-definite-integrals
title: 定积分：变上限积分、对称性与几何应用
category: 高等数学
tags:
  - 高等数学
  - 定积分
  - 变上限积分
  - 反常积分
audience:
  - 应届
  - 实习
level: INTERMEDIATE
minutes: 80
status: PUBLISHED
sort_weight: 46
---

# 定积分：变上限积分、对称性与几何应用

## 这篇解决什么问题

定积分的计算本身不难，失分集中在三处：换元后忘记换积分限、变上限积分求导时漏乘上限的导数、以及奇偶对称性用错。这篇把计算规则固定下来，并补上反常积分收敛性判断和面积、体积公式。

前置知识：不定积分；导数；基本函数图像。

## 知识点讲解

### 1. 定义与性质

定积分是黎曼和的极限，几何上是有向面积。核心性质：

- 线性：$\int_a^b(\alpha f+\beta g)=\alpha\int_a^b f+\beta\int_a^b g$。
- 区间可加：$\int_a^b=\int_a^c+\int_c^b$。
- 保号性：$f\ge 0$ 时 $\int_a^b f\ge 0$。
- 估值定理：$m(b-a)\le\int_a^b f\le M(b-a)$。
- 积分中值定理：$f$ 连续时存在 $\xi\in[a,b]$，$\int_a^b f=f(\xi)(b-a)$。

### 2. 牛顿-莱布尼茨公式

$$\int_a^b f(x)\,dx=F(b)-F(a),\quad F'=f.$$

### 3. 换元与分部

换元必须同时换限：$x=\varphi(t)$，$x=a$ 对应 $t=\alpha$，$x=b$ 对应 $t=\beta$，则

$$\int_a^b f(x)dx=\int_\alpha^\beta f(\varphi(t))\varphi'(t)\,dt.$$

定积分分部：$\int_a^b u\,dv=[uv]_a^b-\int_a^b v\,du$。

### 4. 变上限积分

若 $f$ 连续，$\Phi(x)=\int_a^x f(t)dt$ 可导且 $\Phi'(x)=f(x)$。复合情形：

$$\frac{d}{dx}\int_a^{\varphi(x)}f(t)dt=f(\varphi(x))\varphi'(x).$$

上下限都含 $x$ 时拆成两段再分别求导。

### 5. 对称性

- $f$ 为奇函数：$\int_{-a}^{a}f=0$。
- $f$ 为偶函数：$\int_{-a}^{a}f=2\int_0^a f$。
- 周期为 $T$ 的函数在任意长度为 $T$ 的区间上积分相等。

### 6. 反常积分

- 无穷区间：$\int_1^\infty\frac{dx}{x^p}$ 当 $p>1$ 收敛，$p\le1$ 发散。
- 瑕积分：$\int_0^1\frac{dx}{x^p}$ 当 $p<1$ 收敛，$p\ge1$ 发散。

### 7. 几何应用

- 面积：$S=\int_a^b|f(x)-g(x)|dx$。
- 旋转体体积（绕 $x$ 轴）：$V=\pi\int_a^b f^2(x)dx$。
- 平行截面面积已知：$V=\int_a^b A(x)dx$。

### 8. 常见误区

- 换元后仍用原上下限。
- 变上限求导漏乘 $\varphi'(x)$。
- 把奇函数对称性用在非对称区间。
- 面积计算不加绝对值，导致上下曲线交叉时结果抵消。

## 例题

### 例题 1

求 $\displaystyle\int_0^\pi x\sin x\,dx$。

**解**：取 $u=x$，$dv=\sin x\,dx$，$v=-\cos x$，

$$\int_0^\pi x\sin x\,dx=[-x\cos x]_0^\pi+\int_0^\pi\cos x\,dx=\pi+0=\pi.$$

### 例题 2

设 $F(x)=\displaystyle\int_0^{x^2}\sin t\,dt$，求 $F'(x)$。

**解**：由变上限积分求导公式，$F'(x)=\sin(x^2)\cdot 2x=2x\sin(x^2)$。

### 例题 3

求 $\displaystyle\int_{-1}^{1}(x^3+x^2)\,dx$。

**解**：$x^3$ 是奇函数，在对称区间积分为 0；$x^2$ 是偶函数，

$$\int_{-1}^{1}x^2dx=2\int_0^1x^2dx=\frac23.$$

所以原积分为 $\frac23$。

## 练习

1. 求 $\displaystyle\int_0^1 xe^{x^2}dx$。
2. 求 $\displaystyle\int_0^{\pi/2}\sin^2x\,dx$。
3. 求 $\displaystyle\int_0^1\frac{dx}{1+x^2}$。
4. 判断 $\displaystyle\int_0^1\frac{dx}{\sqrt x}$ 是否收敛，若收敛求值。
5. 求曲线 $y=x^2$ 与 $y=x$ 围成的面积。

### 答案解析

1. $\frac12\int_0^1e^{x^2}d(x^2)=\frac12(e-1)$。
2. $\sin^2x=\frac{1-\cos 2x}{2}$，积分得 $\frac12\cdot\frac{\pi}{2}=\frac{\pi}{4}$。
3. $\arctan 1-\arctan 0=\frac{\pi}{4}$。
4. 收敛。$\int_0^1x^{-1/2}dx=[2\sqrt x]_0^1=2$，这里 $p=\frac12<1$。
5. 交点 $x=0,1$，$S=\int_0^1(x-x^2)dx=\frac12-\frac13=\frac16$。
