/**
 * 管理员权限判断（前端仅控制入口可见性，最终以后端校验为准）
 * -------------------------------------------------
 * - 角色统一读 `role === 'ADMIN'`，不在组件里散落字段名；
 * - 每次以 /users/me 的真实返回为准，不用本地缓存的登录展示字段；
 * - 未登录、接口失败、字段缺失一律 fail-closed。
 */
import { computed, ref } from 'vue'

import { isAdminUser } from '@/api/learningResources'
import { getMyProfile } from '@/api/profile'
import { getToken } from './useAuth'

const isAdmin = ref(false)
const checking = ref(false)
let lastCheckedToken = null
let pending = null

async function check({ force = false } = {}) {
  const token = getToken()
  if (!token) {
    isAdmin.value = false
    lastCheckedToken = null
    return false
  }
  if (!force && lastCheckedToken === token && !pending) {
    return isAdmin.value
  }
  if (pending) return pending

  checking.value = true
  pending = getMyProfile()
    .then((user) => {
      isAdmin.value = isAdminUser(user)
      lastCheckedToken = token
      return isAdmin.value
    })
    .catch(() => {
      isAdmin.value = false
      lastCheckedToken = token
      return false
    })
    .finally(() => {
      checking.value = false
      pending = null
    })

  return pending
}

/** 路由守卫用：不依赖组件生命周期 */
export function ensureAdminAccess(options) {
  return check(options)
}

export function useAdminAccess() {
  return {
    isAdmin: computed(() => isAdmin.value),
    checking: computed(() => checking.value),
    checkAdminAccess: check,
  }
}
