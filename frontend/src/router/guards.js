/**
 * 全局路由守卫（对应本轮调整）
 * -------------------------------------------------
 * 访客可浏览全部页面，因此路由层不再做强制登录跳转。
 *
 * 职责只剩两件：
 * 1. 同步 document.title；
 * 2. 已登录用户访问登录页时，按 redirect 回跳（默认首页）。
 *
 * meta.requiresAuth 的语义已改为「该页面的操作需要登录」，
 * 仅作为页面/后续请求层的标注，由 useAuthGuard 与 handleUnauthorized 负责拦截。
 */
import { ensureAdminAccess } from '@/composables/useAdminAccess'
import { getToken } from '@/composables/useAuth'

/** 从 query 中取出安全的站内回跳地址，避免开放重定向 */
function resolveRedirect(rawRedirect) {
  if (typeof rawRedirect !== 'string') return '/'
  if (!rawRedirect.startsWith('/') || rawRedirect.startsWith('//')) return '/'
  return rawRedirect
}

export function registerGuards(router) {
  router.beforeEach(async (to) => {
    document.title = to.meta.title ? `${to.meta.title} - OfferPilot` : 'OfferPilot'

    // 已登录直接访问登录页时，回到来源页面，避免重复登录
    if (to.name === 'login' && getToken()) {
      return resolveRedirect(to.query.redirect)
    }

    // 管理员页面：以 /users/me 的 role 为准，未登录/接口失败/非 ADMIN 一律拒绝
    if (to.meta.requiresAdmin) {
      const allowed = await ensureAdminAccess()
      if (!allowed) return { name: 'home' }
    }

    return true
  })
}
