import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import { getMyProfile } from '@/api/profile'
import { getToken, updateCurrentUser } from '@/composables/useAuth'

// Element Plus 官方深色变量（需要配合 html.dark；本项目由 theme-sync.js 按用户选择 / 系统偏好切换）
import 'element-plus/theme-chalk/dark/css-vars.css'
// 全局主题：必须放在最后，确保覆盖在按需注入的 Element Plus 组件样式之后
import '@/styles/index.css'
import '@/styles/theme-sync'

/**
 * 说明：
 * 1. 不再全量注册 Element Plus，也不循环注册全部 @element-plus/icons-vue 图标。
 *    组件与 ElMessage 等 API 由 unplugin-auto-import / unplugin-vue-components 按需引入。
 * 2. 业务图标统一使用 lucide-vue-next，在各自组件中显式 import，便于按需打包。
 */
/**
 * 启动流程：
 * DEV 且 VITE_USE_MOCK 未显式关闭时，先安装 /api/v1 fetch mock（fixtures + 场景拦截），
 * 再挂载应用，确保首屏请求也能命中 mock；生产构建不会执行该分支。
 */
async function bootstrap() {
  // 编译期常量：DEV=true、PROD=false。生产构建会把下面整个分支（含动态 import 与 mock 模块）静态剔除，
  // 因此部署阶段即便设置 VITE_USE_MOCK 也不会生效。
  if (import.meta.env.DEV && !import.meta.env.PROD && import.meta.env.VITE_USE_MOCK !== 'false') {
    const { installMockFetch } = await import('./mocks')
    installMockFetch()
  }

  const app = createApp(App)
  app.use(router)
  app.mount('#app')

  // 已登录用户：用服务端最新资料覆盖本地缓存。
  // 换设备、管理员改角色或昵称变更后，顶栏/个人中心不会继续显示登录那一刻的旧信息。
  if (getToken()) {
    getMyProfile()
      .then((user) => {
        if (user) updateCurrentUser(user)
      })
      .catch(() => {})
  }
}

bootstrap()
