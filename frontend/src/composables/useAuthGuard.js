/**
 * 登录拦截（对应本轮「访客可浏览、操作才要求登录」）
 * -------------------------------------------------
 * 访客浏览不受限制；页面内需要鉴权的动作统一调用 requireAuth：
 * - 已登录：直接执行传入的回调；
 * - 未登录：打开全站共享的登录提示（LoginPrompt），并记录当前地址，
 *   用户选择「去登录」后带回 redirect，登录成功即回跳原页面。
 *
 * 之所以选「composable + 全局提示组件」而不是路由守卫：
 * 1. 动作粒度的鉴权更符合"浏览免费、操作需登录"的产品语义；
 * 2. 弹层提示不打断浏览，比直接跳登录页更轻；
 * 3. 判断逻辑只写一次，各页面只关心"失败后要做什么"。
 */
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { getToken } from './useAuth'

/** 登录提示是否可见（模块级单例，所有页面共享） */
const promptVisible = ref(false)
/** 触发拦截时所在的页面地址，用于登录后回跳 */
const redirectPath = ref('/')

export function useAuthGuard() {
  const router = useRouter()

  /**
   * 需要登录才能继续的动作入口。
   * @param {Function} [action] 已登录时要执行的占位行为（当前多为"功能待接入"提示）
   * @param {{ redirectTo?: string }} [options] 登录后的回跳地址，默认当前页面
   * @returns {boolean} 是否已放行
   */
  function requireAuth(action, options = {}) {
    if (getToken()) {
      action?.()
      return true
    }

    redirectPath.value = options.redirectTo || router.currentRoute.value.fullPath || '/'
    promptVisible.value = true
    return false
  }

  return { requireAuth }
}

/** LoginPrompt 组件专用：读取/关闭共享提示并跳转登录页 */
export function useLoginPrompt() {
  const router = useRouter()

  function goLogin() {
    const target = redirectPath.value || '/'
    promptVisible.value = false
    router.push({ name: 'login', query: { redirect: target } })
  }

  function dismiss() {
    promptVisible.value = false
  }

  return { promptVisible, goLogin, dismiss }
}
