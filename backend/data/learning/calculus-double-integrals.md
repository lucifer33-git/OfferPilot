---
id: calculus-double-integrals
title: 二重积分：直角坐标、极坐标与交换次序
category: 高等数学
tags:
  - 高等数学
  - 二重积分
  - 极坐标
  - 积分区域
audience:
  - 应届
  - 实习
level: INTERMEDIATE
minutes: 75
status: PUBLISHED
sort_weight: 44
---

# 二重积分：直角坐标、极坐标与交换次序

## 这篇解决什么问题

二重积分的失分点几乎都在“画不出积分区域”和“极坐标漏乘 $r$”。这篇把区域表达式、上下限确定、极坐标转换和交换次序拆成可执行步骤，并用对称性减少计算量。

前置知识：定积分计算；平面直角坐标与极坐标；圆的方程。

## 知识点讲解

### 1. 二重积分的含义

$$\iint_D f(x,y)\,d\sigma$$

是曲顶柱体的有向体积。$f\equiv1$ 时结果等于区域 $D$ 的面积。性质与定积分类似：线性、区域可加、保号。

### 2. 直角坐标：X 型与 Y 型

X 型区域：$a\le x\le b$，$\varphi_1(x)\le y\le\varphi_2(x)$，

$$\iint_D f\,d\sigma=\int_a^b dx\int_{\varphi_1(x)}^{\varphi_2(x)}f(x,y)\,dy.$$

Y 型区域：$c\le y\le d$，$\psi_1(y)\le x\le\psi_2(y)$，

$$\iint_D f\,d\sigma=\int_c^d dy\int_{\psi_1(y)}^{\psi_2(y)}f(x,y)\,dx.$$

确定上下限的方法：把区域投影到坐标轴，画一条平行于内层积分变量的直线，穿入点是下限、穿出点是上限。

### 3. 交换积分次序

当内层积分算不出来时，交换次序往往能解。步骤：由原上下限写出 $D$ 的不等式 → 重新画图 → 按新次序写上下限。

例：$\int_0^1dy\int_y^1f\,dx$ 的区域是 $0\le y\le1$，$y\le x\le1$，即三角形 $0\le x\le1$，$0\le y\le x$，交换后为 $\int_0^1dx\int_0^xf\,dy$。

### 4. 极坐标

令 $x=r\cos\theta$，$y=r\sin\theta$，面积元 $d\sigma=r\,dr\,d\theta$，**不要漏掉 $r$**。

$$\iint_D f\,d\sigma=\int_{\theta_1}^{\theta_2}d\theta\int_{r_1(\theta)}^{r_2(\theta)}f(r\cos\theta,r\sin\theta)\,r\,dr.$$

常见区域：

| 区域 | $\theta$ 范围 | $r$ 范围 |
|---|---|---|
| 圆心在原点、半径 $a$ 的圆 | $0\sim2\pi$ | $0\sim a$ |
| 第一象限单位圆 | $0\sim\frac{\pi}{2}$ | $0\sim1$ |
| 圆 $x^2+y^2\le2x$ | $-\frac{\pi}{2}\sim\frac{\pi}{2}$ | $0\sim2\cos\theta$ |

### 5. 对称性

- $D$ 关于 $y$ 轴对称：$f$ 对 $x$ 为奇函数时积分为 0，为偶函数时等于 $2\iint_{D_1}$。
- $D$ 关于 $x$ 轴对称同理。
- $D$ 关于原点对称：$f$ 为奇函数（$f(-x,-y)=-f(x,y)$）时积分为 0。

### 6. 常见误区

- 极坐标漏乘 $r$。
- 内层上下限写成常数或包含外层变量顺序颠倒。
- 交换次序时不重新画图，直接对调上下限。
- 区域被拆成多块时漏掉其中一块。

## 例题

### 例题 1

计算 $\displaystyle\iint_D(x+y)\,d\sigma$，其中 $D$ 由 $y=0$、$x=1$、$y=x$ 围成。

**解**：区域为 $0\le x\le1$，$0\le y\le x$。

$$\int_0^1dx\int_0^x(x+y)dy=\int_0^1\left(x^2+\frac{x^2}{2}\right)dx=\frac32\cdot\frac13=\frac12.$$

### 例题 2

计算 $\displaystyle\iint_D e^{-x^2-y^2}d\sigma$，其中 $D$ 是第一象限内的单位圆盘。

**解**：用极坐标，$0\le\theta\le\frac{\pi}{2}$，$0\le r\le1$，

$$\int_0^{\pi/2}d\theta\int_0^1e^{-r^2}r\,dr=\frac{\pi}{2}\cdot\left[-\frac12e^{-r^2}\right]_0^1=\frac{\pi}{4}\left(1-e^{-1}\right).$$

### 例题 3

交换积分次序：$\displaystyle\int_0^1dx\int_x^1f(x,y)\,dy$。

**解**：原区域为 $0\le x\le1$，$x\le y\le1$，即 $0\le y\le1$，$0\le x\le y$。交换后为

$$\int_0^1dy\int_0^yf(x,y)\,dx.$$

## 练习

1. 计算 $\displaystyle\iint_Dxy\,d\sigma$，$D:0\le x\le1,\ 0\le y\le2$。
2. 用极坐标求圆 $x^2+y^2\le4$ 的面积。
3. 计算 $\displaystyle\iint_D(x^2+y^2)\,d\sigma$，$D:x^2+y^2\le1$。
4. 交换积分次序：$\displaystyle\int_0^1dy\int_0^yf(x,y)\,dx$。
5. 计算由 $y=x$、$y=2x$、$x=1$ 围成区域的面积。

### 答案解析

1. 变量可分离，$\int_0^1x\,dx\cdot\int_0^2y\,dy=\frac12\cdot2=1$。
2. $\int_0^{2\pi}d\theta\int_0^2r\,dr=2\pi\cdot2=4\pi$。
3. 极坐标下 $\int_0^{2\pi}d\theta\int_0^1r^2\cdot r\,dr=2\pi\cdot\frac14=\frac{\pi}{2}$。
4. 区域为 $0\le y\le1$，$0\le x\le y$，即 $0\le x\le1$，$x\le y\le1$，故为 $\int_0^1dx\int_x^1f(x,y)\,dy$。
5. $S=\int_0^1dx\int_x^{2x}dy=\int_0^1x\,dx=\frac12$。
