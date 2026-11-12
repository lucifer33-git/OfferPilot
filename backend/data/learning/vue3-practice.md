---
id: vue3-practice
title: Vue3 实战：组合式 API、路由与状态管理
category: 计算机类
tags:
  - Vue3
  - 组合式API
  - Vue Router
  - Pinia
  - 前端开发
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 90
status: PUBLISHED
sort_weight: 125
---

# Vue3 实战：组合式 API、路由与状态管理

## 这篇解决什么问题

会背 Vue 指令不等于能交付项目。Vue3 校招考察的是组件拆分、响应式边界、路由与状态管理，以及能否把一个页面拆成可维护的模块。本文用一个“学习任务管理”单页应用串起 `<script setup>`、`ref/reactive`、`computed/watch`、组件通信、Vue Router、Pinia 与接口请求。

## 前置知识

- HTML、CSS、JavaScript 基础，理解 ES Module 的 `import/export`。
- 会用 npm 安装依赖、运行 `npm run dev`。
- 了解 Promise 与 `async/await`。

## 知识点拆解

### 知识点 1：工程与模板

**概念**：用 Vite 创建项目：`npm create vite@latest my-app -- --template vue`，安装依赖后运行。

**为什么重要**：掌握单文件组件的 `template/script/style` 三段结构，`v-if`、`v-for`、`v-bind`、`v-on`、`v-model`。`v-for` 必须写 `:key`，避免复用错位。

**易错点**：解构 `reactive` 对象后继续使用解构变量，响应性丢失。

**可执行练习**：用 Vite 创建 Vue3 项目，实现一个计数器与待办清单，不使用任何 UI 组件库。

### 知识点 2：响应式与组合式 API

**概念**：`ref` 适合基本类型与单个对象，模板中自动解包；`reactive` 适合对象，但解构会丢失响应性。

**为什么重要**：`computed` 用于派生值，`watch` 用于副作用，`watchEffect` 自动收集依赖。把逻辑抽成 `useXxx` 组合函数，例如 `useTaskFilter`、`useRequest`。```vue <script setup> import { computed, ref } from 'vue' const tasks = ref([{ id: 1, title: '学习 Vue3', done: false }]) const keyword = ref('') const filtered = computed(() => tasks.value.filter((task) => task.title.includes(keyword.value.trim()) ) function toggle(id) { const task = tasks.value.find((item) => item.id === id) if (task) task.done = !task.done } </script> ```

**易错点**：在 `watch` 中修改被监听的值，造成循环触发。

**可执行练习**：把待办清单拆成 `TaskList`、`TaskItem`、`TaskForm` 三个组件，用 props/emit 通信。

### 知识点 3：组件通信与表单

**概念**：需要能说明并实际使用 `props` 向下、`emit` 向上、`v-model` 双向绑定、插槽与作用域插槽。

**为什么重要**：复杂状态不要层层透传，交给 Pinia。表单要处理校验、提交中状态、失败重试与重复提交。

**易错点**：用 `v-if` 和 `v-for` 同时作用在同一元素上，优先级与可读性都差。

**可执行练习**：增加 `useTaskStore`，管理任务增删改查与筛选条件，组件通过 `storeToRefs` 读取。

### 知识点 4：路由与状态管理

**概念**：Vue Router：动态路由、嵌套路由、编程式导航、路由守卫。

**为什么重要**：Pinia：`defineStore`、`state/getters/actions`，组件中用 `storeToRefs` 保留响应性。接口层单独封装，统一处理超时、错误码与加载状态。

**易错点**：所有状态都放进全局 store，组件本身失去内聚性。

**可执行练习**：配置 Vue Router，增加 `/tasks` 与 `/tasks/:id` 两个路由，详情页展示任务信息。

### 知识点 5：综合项目

**概念**：做一个任务管理单页应用：任务列表、筛选、新增、编辑、删除、详情页、登录态模拟。

**为什么重要**：要求组件单文件不超过 300 行，接口请求与业务逻辑分离，关键路径有错误提示与空态。交付前做一次自检：确认所有列表都有 `:key`，所有异步按钮都有提交中状态，所有页面都能处理空数据与请求失败。把公共的加载态、错误提示抽成组合函数，避免每个页面各写一套。最后用生产构建产物验证一次，开发环境正常不代表上线正常。

**易错点**：接口请求直接写在模板组件里，无法复用也难以测试。

**可执行练习**：封装 `request` 函数，统一处理 `loading`、错误提示与超时；用一个公开 JSON 接口验证。

## 可执行练习

1. 用 Vite 创建 Vue3 项目，实现一个计数器与待办清单，不使用任何 UI 组件库。
2. 把待办清单拆成 `TaskList`、`TaskItem`、`TaskForm` 三个组件，用 props/emit 通信。
3. 增加 `useTaskStore`，管理任务增删改查与筛选条件，组件通过 `storeToRefs` 读取。
4. 配置 Vue Router，增加 `/tasks` 与 `/tasks/:id` 两个路由，详情页展示任务信息。
5. 封装 `request` 函数，统一处理 `loading`、错误提示与超时；用一个公开 JSON 接口验证。
6. 用 `npm run build` 产物部署到本地静态服务器，检查刷新详情页是否 404，并说明如何修复。

## 常见误区

- 解构 `reactive` 对象后继续使用解构变量，响应性丢失。
- 在 `watch` 中修改被监听的值，造成循环触发。
- 用 `v-if` 和 `v-for` 同时作用在同一元素上，优先级与可读性都差。
- 所有状态都放进全局 store，组件本身失去内聚性。
- 接口请求直接写在模板组件里，无法复用也难以测试。
- 自定义组件用 `v-model` 时没有按 `modelValue` 与 `update:modelValue` 的约定实现，双向绑定失效。
- 把接口返回的原始数据直接塞进表单，缺少字段映射与默认值，编辑页出现大量空值。
- 只测开发环境，不检查生产构建后的路由与静态资源路径。

## 参考链接

- Vue3 官方中文文档：https://cn.vuejs.org/guide/
- Vue Router 官方文档：https://router.vuejs.org/zh/
- Pinia 官方文档：https://pinia.vuejs.org/zh/
- Vite 官方文档：https://cn.vite.dev/guide/
