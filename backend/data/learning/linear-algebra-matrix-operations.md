---
id: linear-algebra-matrix-operations
title: 矩阵运算：乘法、逆矩阵与伴随矩阵
category: 线性代数
tags:
  - 线性代数
  - 矩阵
  - 逆矩阵
  - 伴随矩阵
audience:
  - 应届
  - 实习
level: BEGINNER
minutes: 65
status: PUBLISHED
sort_weight: 41
---

# 矩阵运算：乘法、逆矩阵与伴随矩阵

## 这篇解决什么问题

矩阵乘法的不可交换性、逆矩阵的求法和伴随矩阵公式是三个高频考点，也是容易在计算中出错的地方。这篇把乘法规则、可逆的等价条件、$A^{-1}$ 与 $A^*$ 的关系整理成可以直接套用的清单。

前置知识：行列式计算；矩阵的转置；线性方程组的表示。

## 知识点讲解

### 1. 乘法规则

$A_{m\times s}B_{s\times n}=C_{m\times n}$，其中 $c_{ij}=\sum_{k=1}^s a_{ik}b_{kj}$。相乘要求**左矩阵的列数等于右矩阵的行数**。

矩阵乘法不满足交换律：一般 $AB\ne BA$；也不满足消去律：$AB=AC$ 且 $A\ne0$ 推不出 $B=C$。

但以下成立：

$$(AB)^T=B^TA^T,\qquad (AB)^{-1}=B^{-1}A^{-1}\ (\text{均可逆}),\qquad |AB|=|A||B|.$$

### 2. 逆矩阵

$A$ 可逆当且仅当 $|A|\ne0$，此时

$$AA^{-1}=A^{-1}A=E,\qquad A^{-1}=\frac{1}{|A|}A^*.$$

可逆的等价说法：$|A|\ne0$；$r(A)=n$；$Ax=0$ 只有零解；$A$ 的列向量线性无关；$A$ 可表示为若干初等矩阵的乘积。

### 3. 伴随矩阵

$A^*$ 的元素是 $A$ 的代数余子式按**转置**排列。核心公式：

$$AA^*=A^*A=|A|E,\qquad |A^*|=|A|^{n-1},\qquad (A^*)^{-1}=\frac{A}{|A|}.$$

### 4. 求逆的两种方法

- 二阶公式：$\begin{pmatrix}a&b\\c&d\end{pmatrix}^{-1}=\dfrac{1}{ad-bc}\begin{pmatrix}d&-b\\-c&a\end{pmatrix}$。
- 初等行变换：$(A\mid E)\to(E\mid A^{-1})$。

### 5. 分块矩阵

分块对角矩阵的逆：

$$\begin{pmatrix}A&0\\0&B\end{pmatrix}^{-1}=\begin{pmatrix}A^{-1}&0\\0&B^{-1}\end{pmatrix}.$$

分块三角矩阵求逆需要先明确分块乘法顺序，不能直接对每块取逆。

### 6. 矩阵方程

$AX=B$ 且 $A$ 可逆时，$X=A^{-1}B$；$XA=B$ 时，$X=BA^{-1}$。注意左右乘的位置不能颠倒。

### 7. 常见误区

- 认为 $AB=BA$。
- 把 $(AB)^{-1}$ 写成 $A^{-1}B^{-1}$，正确顺序是 $B^{-1}A^{-1}$。
- 求伴随矩阵时忘记转置。
- 矩阵方程中把 $A^{-1}B$ 与 $BA^{-1}$ 混用。

## 例题

### 例题 1

设 $A=\begin{pmatrix}1&2\\3&4\end{pmatrix}$，求 $A^{-1}$。

**解**：$|A|=1\cdot4-2\cdot3=-2$，

$$A^{-1}=\frac{1}{-2}\begin{pmatrix}4&-2\\-3&1\end{pmatrix}=\begin{pmatrix}-2&1\\ \frac32&-\frac12\end{pmatrix}.$$

### 例题 2

设 $A=\begin{pmatrix}1&2\\3&4\end{pmatrix}$，$B=\begin{pmatrix}1\\2\end{pmatrix}$，解 $AX=B$。

**解**：$X=A^{-1}B=\begin{pmatrix}-2&1\\ \frac32&-\frac12\end{pmatrix}\begin{pmatrix}1\\2\end{pmatrix}=\begin{pmatrix}0\\ \frac12\end{pmatrix}$。

代回验证：$A X=\begin{pmatrix}1&2\\3&4\end{pmatrix}\begin{pmatrix}0\\ \frac12\end{pmatrix}=\begin{pmatrix}1\\2\end{pmatrix}=B$。

### 例题 3

设 $A$ 为三阶矩阵，$|A|=2$，求 $|A^*|$ 与 $|(A^*)^{-1}|$。

**解**：$|A^*|=|A|^{3-1}=2^2=4$。$(A^*)^{-1}=\frac{A}{|A|}$，故 $|(A^*)^{-1}|=\left|\frac{A}{2}\right|=\frac{1}{2^3}|A|=\frac{1}{4}$。

## 练习

1. 计算 $\begin{pmatrix}1&2\\3&4\end{pmatrix}\begin{pmatrix}0&1\\1&0\end{pmatrix}$。
2. 求 $\begin{pmatrix}2&1\\1&1\end{pmatrix}^{-1}$。
3. 设 $A$ 可逆，化简 $(A^{-1}B)^{-1}$。
4. 设 $A=\begin{pmatrix}1&2\\0&1\end{pmatrix}$，求 $A^2$ 与 $A^3$。
5. 判断：若 $AB=0$，则 $A=0$ 或 $B=0$。

### 答案解析

1. $\begin{pmatrix}2&1\\4&3\end{pmatrix}$。右乘交换矩阵相当于交换两列。
2. 行列式为 $2\cdot1-1\cdot1=1$，逆矩阵为 $\begin{pmatrix}1&-1\\-1&2\end{pmatrix}$。
3. $(A^{-1}B)^{-1}=B^{-1}(A^{-1})^{-1}=B^{-1}A$。
4. $A^2=\begin{pmatrix}1&4\\0&1\end{pmatrix}$，$A^3=\begin{pmatrix}1&6\\0&1\end{pmatrix}$。
5. 错误。例如 $A=\begin{pmatrix}1&0\\0&0\end{pmatrix}$，$B=\begin{pmatrix}0&0\\0&1\end{pmatrix}$，$AB=0$ 但两者都不为零矩阵。
