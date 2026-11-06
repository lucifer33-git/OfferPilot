import { createApp } from 'vue'

import App from './App.vue'
import router from './router'

// Element Plus 官方深色变量（需要配合 html.dark；本项目由 theme-sync.js 跟随系统切换）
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
  const useMock = import.meta.env.VITE_USE_MOCK !== 'false'
  if (import.meta.env.DEV && useMock) {
    const { installMockFetch } = await import('./mocks')
    installMockFetch()
  }

  const app = createApp(App)
  app.use(router)
  app.mount('#app')
}

bootstrap()
