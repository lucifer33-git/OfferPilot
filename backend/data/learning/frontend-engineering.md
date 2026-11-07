---
id: frontend-engineering
title: 前端工程化：构建、类型、质量与部署
category: 计算机类
tags:
  - 前端工程化
  - Vite
  - Webpack
  - TypeScript
  - ESLint
  - 构建优化
audience:
  - 实习
  - 应届
level: INTERMEDIATE
minutes: 80
status: PUBLISHED
sort_weight: 115
---

# 前端工程化：构建、类型、质量与部署

## 这篇解决什么问题

能写页面只是前端的一半。真实项目还要回答：依赖怎么管、开发环境怎么起、代码怎么拆分、类型怎么检查、构建产物多大、上线后怎么回滚。本文给出一套最小但完整的工程化流程，适用于 Vue 或 React 项目，重点讲清每个工具解决什么问题，而不是堆配置。

## 前置知识

- 完成一个 Vue3 或 React 项目，理解组件与路由。
- 会用 npm 安装依赖、看懂 `package.json`。
- 了解 ES Module 与浏览器缓存的基本概念。

## 分阶段学习路径

**阶段 1：包管理与模块（4 小时）**

理解 `dependencies` 与 `devDependencies` 的区别、语义化版本 `^` 与 `~`、锁文件的作用。提交 `package-lock.json`，不要提交 `node_modules`。区分 CommonJS 与 ESM，理解 `import` 会被构建工具处理成浏览器可执行的产物。

**阶段 2：开发与构建（8 小时）**

用 Vite 起项目，理解 `dev` 与 `build` 的差异：开发态按需编译、生产态打包压缩。掌握环境变量 `import.meta.env`，敏感配置不能写进前端。配置路径别名、代理、静态资源目录。读一次构建输出，区分入口 chunk、第三方依赖 chunk 与懒加载 chunk。

**阶段 3：类型与代码质量（8 小时）**

TypeScript 开启 `strict`，给 API 响应、组件 props、事件处理写类型。ESLint 负责发现错误与统一规则，Prettier 负责格式，两者职责分开。配置提交前检查：`eslint --max-warnings=0`、`tsc --noEmit`、单元测试。不要为了通过检查而随意加 `eslint-disable`。

**阶段 4：构建优化（8 小时）**

先测量再优化：用构建分析工具查看包体积，按路由做代码分割，动态 `import()` 懒加载非首屏页面；移除未使用依赖；合理使用浏览器缓存与内容哈希。图片压缩、字体子集化、预加载关键资源。优化后记录首屏 JS 体积与加载时间的变化。

**阶段 5：测试与部署（8 小时）**

用 Vitest 写单元测试，覆盖工具函数与关键组件逻辑；用 Testing Library 测用户可见行为，不测内部实现。CI 流程：安装依赖 → 类型检查 → lint → 测试 → 构建 → 上传产物。部署到静态服务器或对象存储，配置 SPA 路由回退；准备回滚方案。

## 可执行练习

1. 用 Vite 创建 Vue 或 React + TypeScript 项目，配置 ESLint、Prettier、Vitest，并让三条命令都能通过。
2. 把一张大图与一个非首屏页面改为懒加载，记录构建前后 chunk 大小。
3. 配置开发代理，解决本地跨域；说明生产环境为什么不能依赖代理。
4. 写 5 个单元测试：2 个工具函数、2 个组件交互、1 个错误分支。
5. 用 GitHub Actions 或同类 CI 跑完整流水线，故意提交一个类型错误，确认 CI 会失败。
6. 部署生产构建，验证刷新深层路由不 404，并写一份回滚步骤。

## 常见误区

- 把构建工具当魔法，不知道 `dev` 与 `build` 产物差异。
- 依赖版本用 `latest`，团队环境不可复现。
- 把密钥写进前端环境变量，误以为打包后不可见。
- 只看构建成功，不看产物大小与首屏加载。
- 用覆盖率当作质量目标，测试全是无断言的快照。
- CI 只在本地跑，合并前没有统一检查。

## 参考链接

- Vite 官方文档：https://cn.vite.dev/guide/
- npm 官方文档：https://docs.npmjs.com/
- ESLint 官方文档：https://eslint.org/docs/latest/
- Vitest 官方文档：https://vitest.dev/guide/
- web.dev 性能学习路径：https://web.dev/learn/performance
