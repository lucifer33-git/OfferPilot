---
id: react-practice
title: React 实战：Hooks、组件状态与 TypeScript
category: 计算机类
tags:
  - React
  - React Hooks
  - TypeScript
  - JSX
  - 前端开发
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 90
status: PUBLISHED
sort_weight: 120
---

# React 实战：Hooks、组件状态与 TypeScript

## 这篇解决什么问题

React 面试常见问题集中在三处：状态是否放在正确的层级、`useEffect` 的依赖是否写对、闭包是否拿到旧值。本文用函数组件与 Hooks 建一个可运行的任务看板，覆盖 JSX、状态提升、副作用、列表渲染、受控表单、路由与 TypeScript 类型。

## 前置知识

- JavaScript：ES6 解构、箭头函数、模块、Promise。
- HTML/CSS：能写基本布局与表单。
- 会用 npm 与命令行；了解 TypeScript 的 `interface` 与联合类型更佳。

## 知识点拆解

### 知识点 1：JSX 与状态

**概念**：用 Vite 创建 React + TypeScript 项目：`npm create vite@latest my-app -- --template react-ts`。

**为什么重要**：掌握 JSX 表达式、条件渲染、列表 `key`、事件处理、`useState`。状态更新是替换而不是合并；对象状态要用展开运算符创建新对象。```tsx type Task = { id: number; title: string; done: boolean } const [tasks, setTasks] = useState<Task[]>([]) const [keyword, setKeyword] = useState('') function toggle(id: number) { setTasks((prev) => prev.map((task) => (task.id === id ? { ...task, done: !task.done } : task)) ) } ```

**易错点**：直接修改状态数组（`tasks.push`），React 检测不到变化。

**可执行练习**：用 React + TypeScript 实现待办清单，完成新增、完成、删除与筛选。

### 知识点 2：Hooks 与副作用

**概念**：需要能说明并实际使用 `useEffect` 的依赖数组、清理函数、`useRef`、`useMemo`、`useCallback`。

**为什么重要**：`useEffect` 用于同步外部系统（请求、订阅、定时器），不要用它计算可由 props/state 推导的值。请求要处理卸载与竞态，可用 `AbortController`。

**易错点**：`useEffect` 依赖缺失，闭包捕获旧值；依赖过多又造成重复请求。

**可执行练习**：把列表拆成 `TaskList`、`TaskItem`、`TaskForm`，说明状态为什么放在父组件。

### 知识点 3：组件设计与表单

**概念**：用 props 向下传递、回调向上通信；状态尽量靠近使用它的组件，必要时提升。

**为什么重要**：受控表单统一用 `value + onChange`，提交时校验必填、长度与重复提交。列表空态、加载态、错误态要分别处理。

**易错点**：用 `useEffect` 同步派生状态，导致渲染两次且难以维护。

**可执行练习**：写一个 `useTasks` 自定义 Hook，封装加载、错误、重试与数据刷新。

### 知识点 4：路由与数据获取

**概念**：React Router 配置嵌套路由与动态参数；数据请求封装成自定义 Hook，统一处理 `loading/error/data`。

**为什么重要**：区分客户端状态与服务端状态，避免把所有数据塞进全局 store。

**易错点**：列表 `key` 用数组下标，删除或排序后组件状态错位。

**可执行练习**：用 `AbortController` 取消快速切换页面时的旧请求，验证不会出现旧数据覆盖新数据。

### 知识点 5：TypeScript 与项目

**概念**：给 props、API 响应、表单值写类型；用联合类型表示状态机；避免滥用 `any`。

**为什么重要**：完成一个任务看板：列表、筛选、新增、编辑、详情、删除，至少 3 个组件与 1 个自定义 Hook。收尾时做一次可维护性检查：组件是否只负责一件事、数据请求是否集中在自定义 Hook、错误与空态是否都有对应界面、类型是否覆盖了接口字段。如果某个组件超过 300 行，说明状态或逻辑该拆分了。最后用 `npm run build` 的产物验证路由刷新与静态资源加载，确保不是只在开发服务器上可用。

**易错点**：过度使用 `useMemo/useCallback`，代码变复杂但收益很小。

**可执行练习**：给 API 响应与组件 props 写 TypeScript 类型，开启 `strict` 后修复所有报错。

## 可执行练习

1. 用 React + TypeScript 实现待办清单，完成新增、完成、删除与筛选。
2. 把列表拆成 `TaskList`、`TaskItem`、`TaskForm`，说明状态为什么放在父组件。
3. 写一个 `useTasks` 自定义 Hook，封装加载、错误、重试与数据刷新。
4. 用 `AbortController` 取消快速切换页面时的旧请求，验证不会出现旧数据覆盖新数据。
5. 给 API 响应与组件 props 写 TypeScript 类型，开启 `strict` 后修复所有报错。
6. 运行 `npm run build`，用生产预览检查路由刷新与静态资源路径。

## 常见误区

- 直接修改状态数组（`tasks.push`），React 检测不到变化。
- `useEffect` 依赖缺失，闭包捕获旧值；依赖过多又造成重复请求。
- 用 `useEffect` 同步派生状态，导致渲染两次且难以维护。
- 列表 `key` 用数组下标，删除或排序后组件状态错位。
- 过度使用 `useMemo/useCallback`，代码变复杂但收益很小。
- 在 `useEffect` 里直接 `setState` 同步另一个状态，形成额外渲染与更新链。
- 请求失败只打印日志，界面没有错误提示，用户只能反复刷新。
- 把所有类型写成 `any`，TypeScript 只剩语法装饰。

## 参考链接

- React 官方教程：https://react.dev/learn
- TypeScript 官方文档：https://www.typescriptlang.org/docs/
- React Router 官方文档：https://reactrouter.com/
- Vite 官方文档：https://cn.vite.dev/guide/
