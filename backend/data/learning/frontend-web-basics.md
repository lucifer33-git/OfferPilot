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

前端校招的第一道门槛不是框架，而是三件基础：页面结构是否语义化、布局是否稳定、JavaScript 是否真的理解事件循环与异步。很多候选人会写 Vue 组件，却说不清 `flex` 与 `grid` 的适用场景，也解释不了 `var`、`let`、闭包和 `this`。本文按知识点组织，每个知识点都给出概念、重要性、易错点与可执行练习，最后落到一个能部署的静态页面。

## 前置知识

- 会用浏览器开发者工具查看元素、修改样式、看网络请求。
- 知道 HTML 是标记语言、CSS 是样式表、JavaScript 是脚本语言。
- 会用命令行进入目录，能用 VS Code 或同类编辑器创建文件。

## 知识点拆解

### 知识点 1：语义化 HTML 与可访问性

**概念**：语义化是用 `header`、`nav`、`main`、`section`、`article`、`footer` 表达页面结构，让浏览器、搜索引擎与读屏软件都能推断内容角色。表单必须把 `label` 与 `input` 通过 `for` / `id` 关联；图片必须有能描述内容的 `alt`；标题层级从 `h1` 到 `h6` 逐级使用，不能为了字号跳级。

**为什么重要**：语义标签直接决定键盘导航、读屏顺序与 SEO。用一堆 `div` 堆出的页面在视觉上可能一样，但读屏软件读不出导航和主体，面试官也会追问“你怎么保证可访问性”。

**易错点**：用 `div` 代替 `button` 导致无法用键盘触发；图片 `alt` 写成“图片”或直接留空；为了字号把 `h3` 写在 `h1` 前面；表单只有 `placeholder` 没有 `label`，读屏时字段没有名称。

**可执行练习**：把一张“个人主页”草图拆成语义标签，包含导航、项目列表、联系方式与页脚；提交前用 HTML Validator 检查，并用键盘 Tab 走一遍，确认每个可交互元素都能获得焦点。

### 知识点 2：盒模型与 `box-sizing`

**概念**：每个元素由 content、padding、border、margin 四层组成。默认 `box-sizing: content-box` 下，声明 `width: 200px` 只约束内容区，实际占位会加上 padding 与 border；改成 `border-box` 后，`width` 表示包含 padding 与 border 的总宽度。

**为什么重要**：布局错位、滚动条意外出现、两栏宽度加起来超过容器，绝大多数都源于盒模型算错。面试里常要求你手算一个元素的真实宽度，答错说明没有真正写过布局。

**易错点**：只给部分元素设置 `border-box`，导致同一行两个盒子宽度口径不一致；给 `width: 100%` 的元素再加 padding，出现横向滚动；用 `margin` 撑开间距，遇到外边距合并时误判为布局失效。

**可执行练习**：写一个宽度 300px 的容器，里面放两个等宽卡片，要求两张卡片加间距正好铺满且不出现横向滚动；分别用 `content-box` 与 `border-box` 实现，记录两者 `getBoundingClientRect()` 的差异。

### 知识点 3：Flexbox 与 Grid 的适用边界

**概念**：Flexbox 面向一维排列，主轴由 `flex-direction` 决定，`justify-content` 控制主轴对齐，`align-items` 控制交叉轴对齐，`gap` 统一间距，`flex-wrap` 决定是否换行。Grid 面向二维布局，用 `grid-template-columns`、`grid-template-rows` 定义轨道，`grid-area` 指定区域；`repeat(auto-fit, minmax(240px, 1fr))` 可以按容器宽度自动决定列数。

**为什么重要**：选错布局模型会让代码越写越绕。导航、按钮组、表单行适合 Flex；卡片墙、仪表盘、整页分栏适合 Grid。能解释“为什么这里用 Grid 而不是 Flex”是前端面试的常见区分点。

**易错点**：用 Flex 做二维卡片墙，靠计算宽度和 `nth-child` 清边距；忘记 `min-width: 0`，子元素内容过长时把 flex 项撑破；在 Grid 容器里继续给子项写 `float`；把 `justify-content` 与 `align-items` 的轴向记反。

**可执行练习**：用 Flexbox 实现三栏布局，窄屏自动变单列，不允许使用绝对定位；再用 Grid 实现自适应卡片列表，列数随宽度变化且卡片等高；在 375px、768px、1280px 三个宽度下截图对比。

### 知识点 4：值类型、引用类型与 `===`

**概念**：JavaScript 的值分为原始类型（`string`、`number`、`boolean`、`null`、`undefined`、`symbol`、`bigint`）与引用类型（对象、数组、函数）。原始类型按值比较，引用类型比较的是内存地址。`==` 会先做类型转换再比较，`===` 不做转换；`NaN === NaN` 为 `false`，判断要用 `Number.isNaN`。

**为什么重要**：状态更新、对象拷贝、数组比较的 bug 大多来自“以为比较的是内容，实际比较的是引用”。React / Vue 的响应式更新也依赖引用是否变化，理解这一点才能解释“为什么改了对象页面不更新”。

**易错点**：用 `===` 比较两个内容相同的对象或数组，得到 `false`；用 `==` 判断 `null` 时把 `undefined` 也算进去却不自知；浅拷贝后修改嵌套对象，原对象被一起改掉；把 `NaN` 与自身比较当作相等。

**可执行练习**：写出 10 组 `==` 与 `===` 的比较结果并解释原因，必须覆盖 `0 == ''`、`null == undefined`、`[] == false`、`NaN`；再用 `structuredClone` 与展开运算符分别拷贝一个嵌套对象，修改嵌套字段后打印原对象。

### 知识点 5：作用域、闭包与 `this` 绑定

**概念**：`var` 是函数作用域并会提升，`let` / `const` 是块级作用域且存在暂时性死区。闭包是函数与其词法环境的组合，内部函数可以访问外部函数作用域中的变量，即使外部函数已经返回。`this` 的指向由调用方式决定：普通调用指向 `undefined`（严格模式）或全局对象，方法调用指向调用者，`call` / `apply` / `bind` 显式指定，箭头函数继承外层 `this`。

**为什么重要**：循环里绑定事件、模块私有状态、防抖节流、React Hooks 的闭包陷阱都依赖这套规则。说不清 `this` 的四种绑定，就无法解释回调里为什么拿不到组件实例。

**易错点**：用 `var` 声明循环变量，所有回调捕获到同一个变量；把对象方法单独赋值给变量后调用，`this` 丢失；在箭头函数里用 `arguments`；认为 `bind` 会立即执行函数。

**可执行练习**：用 `var` 与 `let` 分别写一个循环延迟打印，解释输出差异；实现一个 `debounce(fn, delay)`，要求保留 `this` 与参数；写四个例子分别演示默认绑定、隐式绑定、显式绑定与箭头函数，并标注每次 `this` 的值。

### 知识点 6：事件循环与异步

**概念**：JavaScript 单线程执行，同步代码先跑完，然后清空微任务队列（Promise 的 `then` / `catch` / `finally`、`queueMicrotask`），再取一个宏任务（`setTimeout`、`setInterval`、I/O 回调）执行，如此循环。`async/await` 本质是 Promise 的语法糖，`await` 之后的代码进入微任务。并发控制常用 `Promise.all`（任一失败即整体失败）、`Promise.allSettled`（等待全部结束并返回状态）与 `Promise.race`（取最先结束的结果）。

**为什么重要**：接口串行导致页面慢、错误没有被 `try/catch` 捕获、`setTimeout` 顺序与预期不符，根因都在事件循环。能画出“同步 → 微任务 → 宏任务”的执行顺序，是异步相关面试题的核心。

**易错点**：认为 `setTimeout(fn, 0)` 会立刻执行；在 `forEach` 里 `await`，误以为会串行等待；`Promise.all` 中一个请求失败，其他结果也拿不到；忘记 `await` 导致拿到的是 Promise 而不是数据；`async` 函数抛错没有 `try/catch` 或 `.catch`。

**可执行练习**：给出一段同时包含 `console.log`、`Promise.then`、`setTimeout` 的代码，先手写输出顺序再运行验证；用 `fetch` 请求一个公开 JSON 接口，分别处理成功、HTTP 错误与超时三种状态，并在页面上显示可读错误信息。

### 知识点 7：DOM 事件委托与状态持久化

**概念**：`querySelector` 用于选取元素，`addEventListener` 注册事件。事件冒泡让父元素可以统一处理子元素事件，这就是事件委托：把监听器绑在容器上，通过 `event.target.closest()` 判断实际触发元素。表单提交要用 `preventDefault()` 阻止默认跳转；`localStorage` 只能存字符串，读写前后需要 `JSON.stringify` / `JSON.parse`。

**为什么重要**：列表项动态增删时，逐个绑定监听器容易泄漏且难以维护；事件委托一次绑定即可覆盖新增节点。待办清单是校招作品里最常见的练手项目，能否讲清委托与持久化直接体现 DOM 基本功。

**易错点**：在容器上监听却在子元素上重复绑定，导致一次点击触发多次；用 `event.target` 直接判断而不用 `closest`，点到图标就失效；把对象直接塞进 `localStorage` 得到 `[object Object]`；删除节点后忘记同步本地存储，刷新又出现。

**可执行练习**：手写待办清单，支持新增、完成、删除、筛选与刷新后保留；事件必须绑定在列表容器上，并在代码注释里说明事件委托的冒泡路径；用 `localStorage` 持久化，读取时对损坏的 JSON 做兜底。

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
