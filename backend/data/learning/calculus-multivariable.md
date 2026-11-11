---
id: calculus-multivariable
title: 多元函数微分：偏导、全微分与条件极值
category: 高等数学
tags:
  - 高等数学
  - 偏导数
  - 全微分
  - 拉格朗日乘数
audience:
  - 应届
  - 实习
level: INTERMEDIATE
minutes: 80
status: PUBLISHED
sort_weight: 45
---

# 多元函数微分：偏导、全微分与条件极值

## 这篇解决什么问题

多元部分的难点是概念层次：偏导存在不代表可微，可微一定连续；求极值时忘了检查 $AC-B^2=0$ 的情况；条件极值不会写拉格朗日函数。这篇把偏导、全微分、无条件极值和条件极值的判定流程逐条固定。

前置知识：一元函数导数；二阶偏导；线性方程组求解。

## 知识点讲解

### 1. 偏导数

$z=f(x,y)$ 对 $x$ 的偏导就是把 $y$ 当常数对 $x$ 求导：

$$f_x(x_0,y_0)=\lim_{\Delta x\to0}\frac{f(x_0+\Delta x,y_0)-f(x_0,y_0)}{\Delta x}.$$

几何上 $f_x$ 是曲面被平面 $y=y_0$ 截出的曲线在点处的切线斜率。

### 2. 全微分

若 $\Delta z=f_x\Delta x+f_y\Delta y+o(\rho)$，$\rho=\sqrt{\Delta x^2+\Delta y^2}$，则

$$dz=f_x\,dx+f_y\,dy.$$

**可微 ⇒ 连续、偏导存在**，但偏导存在不能推出可微。偏导连续是可微的充分条件。

### 3. 复合函数链式法则

$z=f(u,v)$，$u=u(x,y)$，$v=v(x,y)$：

$$\frac{\partial z}{\partial x}=f_u u_x+f_v v_x,\qquad \frac{\partial z}{\partial y}=f_u u_y+f_v v_y.$$

### 4. 隐函数求导

$F(x,y,z)=0$ 确定 $z=z(x,y)$，且 $F_z\ne0$：

$$\frac{\partial z}{\partial x}=-\frac{F_x}{F_z},\qquad \frac{\partial z}{\partial y}=-\frac{F_y}{F_z}.$$

### 5. 无条件极值

步骤：

1. 解方程组 $f_x=0,\ f_y=0$ 得驻点；
2. 记 $A=f_{xx}$，$B=f_{xy}$，$C=f_{yy}$，计算 $\Delta=AC-B^2$；
3. $\Delta>0$ 且 $A>0$ 为极小，$A<0$ 为极大；$\Delta<0$ 不是极值；$\Delta=0$ 需另作判断。

### 6. 条件极值：拉格朗日乘数法

求 $f(x,y)$ 在约束 $\varphi(x,y)=0$ 下的极值，构造

$$L=f(x,y)+\lambda\varphi(x,y),$$

解方程组 $L_x=0,\ L_y=0,\ \varphi=0$，再比较各候选点的函数值。

### 7. 常见误区

- 认为偏导存在就可微。
- 极值判别只算 $AC-B^2$，忘记同时看 $A$ 的符号。
- 拉格朗日函数漏写约束项，或把 $\lambda$ 当成要求解的未知数而忘记回代。
- 求偏导时把另一个变量也当变量处理。

## 例题

### 例题 1

设 $z=x^2y+y^3$，求 $z_x$、$z_y$ 与 $dz$。

**解**：$z_x=2xy$，$z_y=x^2+3y^2$，故 $dz=2xy\,dx+(x^2+3y^2)\,dy$。

### 例题 2

求 $f(x,y)=x^2+y^2-2x$ 的极值。

**解**：$f_x=2x-2=0$，$f_y=2y=0$，驻点 $(1,0)$。$A=f_{xx}=2$，$B=f_{xy}=0$，$C=f_{yy}=2$，$AC-B^2=4>0$ 且 $A>0$，为极小值，$f(1,0)=1-2=-1$。

### 例题 3

求 $z=xy$ 在约束 $x+y=2$ 下的最大值。

**解**：令 $L=xy+\lambda(x+y-2)$。

$$L_x=y+\lambda=0,\quad L_y=x+\lambda=0,\quad x+y=2.$$

由前两式得 $x=y$，代入约束得 $x=y=1$，此时 $z=1$。由约束可解 $y=2-x$，$z=x(2-x)$ 是开口向下的抛物线，故 $x=1$ 确为最大值点。

## 练习

1. 设 $z=e^{xy}$，求 $z_x$、$z_y$。
2. 求 $z=x^2+y^2$ 在 $x+y=1$ 下的最小值。
3. 求 $f(x,y)=x^3+y^3-3xy$ 的极值。
4. 求 $z=x^2y$ 在点 $(1,2)$ 处的全微分。
5. 设 $F(x,y,z)=x^2+y^2+z^2-1=0$，求 $z_x$。

### 答案解析

1. $z_x=ye^{xy}$，$z_y=xe^{xy}$。
2. 令 $L=x^2+y^2+\lambda(x+y-1)$，得 $2x+\lambda=0$，$2y+\lambda=0$，故 $x=y=\frac12$，最小值 $\frac12$。
3. $f_x=3x^2-3y=0$，$f_y=3y^2-3x=0$，得 $y=x^2$，$x=y^2$，即 $x^4=x$，$x=0$ 或 $x=1$。驻点 $(0,0)$、$(1,1)$。$A=6x$，$B=-3$，$C=6y$。$(0,0)$ 处 $AC-B^2=-9<0$，非极值；$(1,1)$ 处 $AC-B^2=27>0$，$A=6>0$，极小值 $f(1,1)=-1$。
4. $z_x=2xy=4$，$z_y=x^2=1$，$dz=4dx+dy$。
5. $F_x=2x$，$F_z=2z$，故 $z_x=-\frac{x}{z}$（$z\ne0$）。
