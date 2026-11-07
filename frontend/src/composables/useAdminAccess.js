/**
 * 管理员权限判断（前端仅控制入口可见性，最终以后端校验为准）
 * -------------------------------------------------
 * - 角色统一读 `role === 'ADMIN'`，不在组件里散落字段名；
 * - 每次以 /users/me 的真实返回为准，不用本地缓存的登录展示字段；
 * - 未登录、接口失败、字段缺失一律 fail-closed。
 */
import { computed, ref } from 'vue'

import { getUserRole, isAdminUser } from '@/api/learningResources'
import { getMyProfile } from '@/api/profile'
import { getStoredUser, getToken } from './useAuth'

const isAdmin = ref(false)
const checking = ref(false)
let lastCheckedToken = null
let pending = null

/**
 * 角色来源优先级：
 * 1. `/users/me` 返回的 `role`（后端契约的主来源）；
 * 2. 登录响应写入 localStorage 的用户缓存 `role`（兼容登录响应先带 role 的情况）；
 * 3. 两处都没有 role 时 fail-closed（后端补齐 /users/me 的 role 后自动恢复）。
 */
function resolveAdmin(user) {
  if (getUserRole(user)) return isAdminUser(user)
  const cached = getStoredUser()
  if (getUserRole(cached)) return isAdminUser(cached)
  return false
}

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
      isAdmin.value = resolveAdmin(user)
      lastCheckedToken = token
      return isAdmin.value
    })
    .catch(() => {
      // /users/me 失败时仍用登录响应缓存的 role 兜底；两处都缺失则 fail-closed
      isAdmin.value = resolveAdmin(null)
      lastCheckedToken = token
      return isAdmin.value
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
