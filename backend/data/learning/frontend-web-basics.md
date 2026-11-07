---
id: frontend-web-basics
title: 前端基础：HTML、CSS 与 JavaScript
category: 计算机类
tags:
  - HTML
  - CSS
  - JavaScript
  - DOM
  - 前端开发
audience:
  - 实习
  - 应届
level: BEGINNER
minutes: 90
status: PUBLISHED
sort_weight: 130
---

# 前端基础：HTML、CSS 与 JavaScript

## 这篇解决什么问题

前端校招的第一道门槛不是框架，而是三件基础：页面结构是否语义化、布局是否稳定、JavaScript 是否真的理解事件循环与异步。很多候选人会写 Vue 组件，却说不清 `flex` 与 `grid` 的适用场景，也解释不了 `var`、`let`、闭包和 `this`。本文用一条可执行路径把这三块打通，最后落到一个能部署的静态页面。

## 前置知识

- 会用浏览器开发者工具查看元素、修改样式、看网络请求。
- 知道 HTML 是标记语言、CSS 是样式表、JavaScript 是脚本语言。
- 会用命令行进入目录，能用 VS Code 或同类编辑器创建文件。

## 分阶段学习路径

**阶段 1：HTML 结构与语义（4 小时）**

掌握 `header`、`nav`、`main`、`section`、`article`、`footer` 的使用场景；表单的 `label`、`input`、`select`、`textarea` 与提交校验；图片的 `alt`；标题层级不跳级。练习把一张“个人主页”草图拆成语义标签，不用 `div` 堆砌。

**阶段 2：CSS 布局（12 小时）**

先理解盒模型（content、padding、border、margin）与 `box-sizing: border-box`，再学 Flexbox 的主轴/交叉轴、`justify-content`、`align-items`、`gap`、`flex-wrap`。Grid 用于二维布局：`grid-template-columns`、`grid-template-rows`、`grid-area`。响应式用媒体查询与相对单位，移动端优先。

```css
.container {
  display: flex;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 16px;
}
```

**阶段 3：JavaScript 语言核心（16 小时）**

掌握基本类型与引用类型、`==` 与 `===`、作用域与闭包、`this` 的四种绑定、原型链、数组方法与对象解构。重点理解事件循环：同步代码 → 微任务（Promise）→ 宏任务（`setTimeout`）。异步部分掌握 `fetch`、`async/await`、错误处理与并发控制（`Promise.all`、`Promise.allSettled`）。

**阶段 4：DOM 与交互（8 小时）**

掌握 `querySelector`、事件监听、事件冒泡与委托、表单提交、`localStorage`。写一个待办清单：新增、完成、删除、筛选、持久化。要求不使用框架，手写状态更新与渲染。

**阶段 5：综合页面（8 小时）**

把 HTML、CSS、JavaScript 合成一个响应式页面：桌面端两栏、移动端单列；包含导航、卡片列表、表单和错误提示。用 Lighthouse 或浏览器性能面板检查首屏，至少修复 3 个可访问性或性能问题。

## 可执行练习

1. 用语义标签写一个个人主页，包含导航、项目列表、联系方式，提交前用 HTML Validator 检查。
2. 用 Flexbox 实现一个三栏布局，窄屏时自动变成单列；不允许使用绝对定位。
3. 用 Grid 实现一个自适应卡片列表，列数随宽度变化，卡片高度一致。
4. 手写待办清单，要求事件绑定在容器上而不是每个按钮上，说明事件委托的原理。
5. 用 `fetch` 请求一个公开 JSON 接口，处理成功、失败、超时三种状态，并在页面上显示错误信息。
6. 用浏览器开发者工具查看一次请求的请求头、响应头、状态码，记录 `Content-Type` 与缓存字段。

## 常见误区

- 用大量 `div` 代替语义标签，导致可访问性与 SEO 变差。
- 用 `float` 或绝对定位做所有布局，窗口一变就错位。
- 把样式写成行内样式，无法复用也难以覆盖。
- 用 `var` 声明循环变量，闭包捕获到同一个变量。
- 认为 `async/await` 会自动捕获所有错误，忘记 `try/catch`。
- 只在本机调试，不检查移动端与键盘操作。

## 参考链接

- MDN HTML 教程：https://developer.mozilla.org/zh-CN/docs/Web/HTML
- MDN CSS 布局教程：https://developer.mozilla.org/zh-CN/docs/Web/CSS/CSS_layout
- MDN JavaScript 指南：https://developer.mozilla.org/zh-CN/docs/Web/JavaScript
- web.dev 前端学习路径：https://web.dev/learn/
