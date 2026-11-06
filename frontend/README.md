# OfferPilot

This template should help get you started developing with Vue 3 in Vite.

## Recommended IDE Setup

[VS Code](https://code.visualstudio.com/) + [Vue (Official)](https://marketplace.visualstudio.com/items?itemName=Vue.volar) (and disable Vetur).

## Recommended Browser Setup

- Chromium-based browsers (Chrome, Edge, Brave, etc.):
  - [Vue.js devtools](https://chromewebstore.google.com/detail/vuejs-devtools/nhdogjmejiglipccpnnnanhbledajbpd)
  - [Turn on Custom Object Formatter in Chrome DevTools](http://bit.ly/object-formatters)
- Firefox:
  - [Vue.js devtools](https://addons.mozilla.org/en-US/firefox/addon/vue-js-devtools/)
  - [Turn on Custom Object Formatter in Firefox DevTools](https://fxdx.dev/firefox-devtools-custom-object-formatters/)

## Customize configuration

See [Vite Configuration Reference](https://vite.dev/config/).

## Project Setup

```sh
npm install
```

### Compile and Hot-Reload for Development

```sh
npm run dev
```

### Compile and Minify for Production

```sh
npm run build
```

### Run Unit Tests with [Vitest](https://vitest.dev/)

```sh
npm run test:unit
```

### Lint with [oxlint](https://oxc.rs/)

```sh
npm run lint
```

## 访客浏览与动作级登录

- 访客可以浏览全部页面（包括 `/dashboard`、个人中心等），路由不会强制跳转登录页。
- `meta.requiresAuth` 现在的含义是「该页面的操作需要登录」，不再是路由拦截开关。
- 页面内的提交、保存、生成报告、发帖、上传等动作统一调用 `useAuthGuard().requireAuth(action)`：
  - 已登录：执行传入的占位动作；
  - 未登录：弹出全站共享的 `LoginPrompt`，选择「去登录」后带上当前地址跳转 `/login?redirect=...`。
- 接口层遇到 401 时统一调用 `router/index.js` 中的 `handleUnauthorized()`（清令牌 + 跳登录页）。

## 演示账号（仅开发模式）

> 仅用于本地预览与联调演示，不可用于生产环境。

| 手机号 | 密码 |
| --- | --- |
| `13800000000` | `Demo@123456` |

- 仅在 `npm run dev`（`import.meta.env.DEV === true`）下有效；登录页会出现「填入演示账号」按钮。
- 登录成功后写入 `demo.` 前缀的占位令牌，工具栏与个人中心会显示「演示用户」及头像占位。
- 生产构建中演示登录分支不会执行，`getToken()` 也会拒绝并清理 `demo.` 前缀令牌，因此不能作为绕过鉴权的后门。

## Mock 测试数据（仅开发模式）

- 数据文件：`src/mocks/fixtures/*.json`（首页、看板、学习规划、社区、求职报告、简历、个人中心、私信、AI 配置）。
- 拦截方式：`src/mocks/index.js` 在启动时替换 `window.fetch`，只拦截 `/api/v1/*`，统一返回 `{ code, message, data }`；不引入 MSW、ORM 或任何真实数据库。
- 环境开关：`VITE_USE_MOCK=false` 时 DEV 也不安装 mock，登录改调真实 `POST /api/v1/auth/login`；默认（未设置或 `true`）使用 mock 与演示账号。
- 当前每个页面可见的样本量：

| 页面 | 数据量 |
| --- | --- |
| 首页 | 4 个统计指标 + 6 条推荐岗位 |
| 数据看板 | 16 条记录（12 岗位 / 2 技能 / 2 热门），每页 5 条，共 4 页；含数据来源信息条 |
| 看板详情 | 每条记录都带职责、要求、文档与实践任务；`hot-001` 含超长正文 |
| 学习规划 | 10 个计划（每页 5）+ 12 份资源（每页 6） |
| 交流社区 | 12 条帖子（每页 5），每条 2 条回复；`post-012` 为超长复盘 |
| 求职报告 | 12 份报告（每页 6）+ 6 条生成任务 |
| 简历排版 | 1 份完整简历（陈思远，上财经济统计学，GPA 3.78） |
| 个人中心 | 10 条通知 + 10 位好友 + 1 套 AI 配置 |
| 私信 | 8 个会话，每个 10 条消息；含未读与超长消息 |

- 场景切换：地址栏追加 `?__scenario=normal|empty|loading|error|restricted`，或使用右下角 DEV 工具栏切换（切换后自动刷新）；场景会记入 `sessionStorage`，直到再次切换。
- 演示账号不限额度：mock 里没有任何次数限制、配额校验或积分扣减逻辑，`entitlement` 字段仅作数据结构占位。

