/**
 * 路由入口（对应规划文档 §6）
 * -------------------------------------------------
 * - History 模式；部署时需配置 SPA fallback（后端/网关责任，本次前端未处理）。
 * - 守卫逻辑独立在 guards.js，方便后续扩展。
 * - handleUnauthorized 提供给未来的接口层使用：令牌失效（401 / 业务错误码）时
 *   清 token 并回登录页，避免各页面重复处理。
 */
import { createRouter, createWebHistory } from 'vue-router'

import { routes } from './routes'
import { registerGuards } from './guards'
import { clearToken } from '@/composables/useAuth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  // 统一滚动行为：切换页面回到顶部
  scrollBehavior() {
    return { top: 0 }
  },
})

registerGuards(router)

/**
 * 401（或后端约定的 4002/4003）统一处理：清除本地令牌并跳转登录页。
 * TODO(接口): 接入请求层后，在响应拦截器中调用本方法。
 */
export function handleUnauthorized(redirectPath) {
  clearToken()

  const current = `${window.location.pathname}${window.location.search}`
  // 已在登录页时只清理令牌，不再重复跳转；登录页自身也不作为回跳目标
  if (current.startsWith('/login')) return

  const redirect = redirectPath || current
  if (redirect.startsWith('/login')) {
    router.replace({ name: 'login' })
    return
  }
  router.replace({ name: 'login', query: { redirect } })
}

export default router
