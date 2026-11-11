---
id: calculus-derivatives
title: 导数与微分：定义、法则与隐函数求导
category: 高等数学
tags:
  - 高等数学
  - 导数
  - 微分
  - 隐函数
audience:
  - 应届
  - 实习
level: BEGINNER
minutes: 70
status: PUBLISHED
sort_weight: 49
---

# 导数与微分：定义、法则与隐函数求导

## 这篇解决什么问题

求导公式会背但组合起来就出错：复合函数漏乘内层导数、隐函数求导忘记 $y$ 是 $x$ 的函数、参数方程直接把 $y$ 对 $t$ 的导数当成对 $x$ 的导数。这篇从定义出发，把四类求导场景固定成步骤。

前置知识：极限的四则运算；基本初等函数；链式法则的思想。

## 知识点讲解

### 1. 导数定义

$$f'(x_0)=\lim_{\Delta x\to 0}\frac{f(x_0+\Delta x)-f(x_0)}{\Delta x}.$$

几何意义是切线斜率，物理意义是瞬时变化率。**可导必连续，连续不一定可导**：$f(x)=|x|$ 在 $x=0$ 连续，但左右导数分别为 $-1$ 和 $1$，不可导。

### 2. 基本求导公式

| 函数 | 导数 |
|---|---|
| $x^\alpha$ | $\alpha x^{\alpha-1}$ |
| $a^x$ | $a^x\ln a$ |
| $\log_a x$ | $\dfrac{1}{x\ln a}$ |
| $\sin x,\ \cos x$ | $\cos x,\ -\sin x$ |
| $\tan x$ | $\sec^2 x$ |
| $\arcsin x$ | $\dfrac{1}{\sqrt{1-x^2}}$ |
| $\arctan x$ | $\dfrac{1}{1+x^2}$ |

### 3. 四则与复合

$$(uv)'=u'v+uv',\qquad \left(\frac{u}{v}\right)'=\frac{u'v-uv'}{v^2}.$$

复合函数链式法则：$y=f(u)$，$u=g(x)$，则 $\frac{dy}{dx}=f'(u)g'(x)$。多层复合逐层乘到底，例如 $y=\ln(\sin x^2)$：

$$y'=\frac{1}{\sin x^2}\cdot\cos x^2\cdot 2x.$$

### 4. 隐函数求导

方程 $F(x,y)=0$ 确定 $y=y(x)$ 时，两边对 $x$ 求导，把 $y$ 看作 $x$ 的函数，遇到 $y$ 就乘 $y'$。

例：$x^2+y^2=1$，两边求导得 $2x+2yy'=0$，所以 $y'=-\frac{x}{y}$（$y\ne 0$）。

### 5. 参数方程求导

$$\frac{dy}{dx}=\frac{dy/dt}{dx/dt},\qquad \frac{d^2y}{dx^2}=\frac{d}{dt}\left(\frac{dy}{dx}\right)\Big/\frac{dx}{dt}.$$

二阶导不能直接把 $\frac{d^2y}{dt^2}$ 除以 $\frac{d^2x}{dt^2}$，必须先对 $t$ 求导再除以 $dx/dt$。

### 6. 对数求导法

幂指函数 $y=u(x)^{v(x)}$ 或多项乘积，先取对数再求导：

$$\ln y=v\ln u,\qquad \frac{y'}{y}=v'\ln u+v\frac{u'}{u}.$$

### 7. 微分

$$dy=f'(x)\,dx.$$

一阶微分形式不变性：无论 $x$ 是自变量还是中间变量，$dy=f'(u)\,du$ 都成立。可导与可微在一元函数中等价。

### 8. 常见误区

- 复合函数漏乘内层导数：$(\sin 2x)'=\cos 2x$ 错误，应为 $2\cos 2x$。
- 隐函数求导把 $y$ 当常数。
- 参数方程二阶导直接用 $y''(t)/x''(t)$。
- 把 $f'(x_0)$ 与 $f'(x)$ 混淆，在分段点求导必须用定义或分别验证左右导数。

## 例题

### 例题 1

求 $y=x^x$（$x>0$）的导数。

**解**：取对数 $\ln y=x\ln x$，两边对 $x$ 求导：

$$\frac{y'}{y}=\ln x+1,\qquad y'=x^x(\ln x+1).$$

### 例题 2

设 $x^2+y^2=1$，求 $\frac{dy}{dx}$ 与 $\frac{d^2y}{dx^2}$。

**解**：$2x+2yy'=0\Rightarrow y'=-\frac{x}{y}$。再对 $x$ 求导：

$$y''=-\frac{y-xy'}{y^2}=-\frac{y+x^2/y}{y^2}=-\frac{y^2+x^2}{y^3}=-\frac{1}{y^3}.$$

### 例题 3

设 $\begin{cases}x=t-\sin t,\\ y=1-\cos t,\end{cases}$ 求 $\frac{dy}{dx}$。

**解**：$\frac{dx}{dt}=1-\cos t$，$\frac{dy}{dt}=\sin t$，所以

$$\frac{dy}{dx}=\frac{\sin t}{1-\cos t}.$$

## 练习

1. 求 $y=\ln(1+x^2)$ 的导数。
2. 求 $y=e^{\sin x}$ 的导数。
3. 设 $x=a\cos^3 t,\ y=a\sin^3 t$，求 $\frac{dy}{dx}$。
4. 求 $y=\dfrac{x}{1+x^2}$ 的二阶导数。
5. 判断 $f(x)=|x|$ 在 $x=0$ 处是否可导，并说明理由。

### 答案解析

1. $y'=\dfrac{2x}{1+x^2}$。
2. $y'=e^{\sin x}\cos x$。
3. $\frac{dx}{dt}=-3a\cos^2t\sin t$，$\frac{dy}{dt}=3a\sin^2t\cos t$，故 $\frac{dy}{dx}=-\tan t$。
4. $y'=\dfrac{1-x^2}{(1+x^2)^2}$，再求导得 $y''=\dfrac{2x(x^2-3)}{(1+x^2)^3}$。
5. 不可导。左导数 $\lim_{h\to0^-}\frac{|h|-0}{h}=-1$，右导数为 $1$，左右导数不相等。
