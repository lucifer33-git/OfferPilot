/**
 * 角色/权限判断（前端仅控制入口可见性，最终以后端校验为准）
 * -------------------------------------------------
 * - 三档角色统一在这里解析：USER / SCHOOL_ADMIN / SUPER_ADMIN；
 * - 角色来源：`/users/me` 的 `role` 优先，登录响应缓存兜底；
 * - 未登录、接口失败、字段缺失、未知角色一律 fail-closed；
 * - 页面与导航不得再自行比较 `role` 字符串，统一走 canAccess。
 */
import { computed, ref } from 'vue'

import { getMyProfile } from '@/api/profile'
import { ROLE, canAccessRole, getUserRole, roleRank } from '@/constants/roles'
import { getStoredUser, getToken } from './useAuth'

const role = ref('')
const checking = ref(false)
let lastCheckedToken = null
let pending = null

/**
 * 角色来源优先级：
 * 1. `/users/me` 返回的 `role`（后端契约的主来源）；
 * 2. 登录响应写入 localStorage 的用户缓存 `role`；
 * 3. 都没有时按无权限处理（fail-closed）。
 */
function resolveRole(user) {
  const fromApi = getUserRole(user)
  if (fromApi) return fromApi
  return getUserRole(getStoredUser())
}

async function check({ force = false } = {}) {
  const token = getToken()
  if (!token) {
    role.value = ''
    lastCheckedToken = null
    return false
  }
  if (!force && lastCheckedToken === token && !pending) {
    return roleRank(role.value) >= 0
  }
  if (pending) return pending

  checking.value = true
  pending = getMyProfile()
    .then((user) => {
      role.value = resolveRole(user)
      lastCheckedToken = token
      return roleRank(role.value) >= 0
    })
    .catch(() => {
      // /users/me 失败时仍用登录响应缓存的 role 兜底；两处都缺失则 fail-closed
      role.value = resolveRole(null)
      lastCheckedToken = token
      return roleRank(role.value) >= 0
    })
    .finally(() => {
      checking.value = false
      pending = null
    })

  return pending
}

/** 路由守卫用：不依赖组件生命周期 */
export function ensureRoleAccess(required) {
  return check().then(() => canAccessRole(required, role.value))
}

/** 兼容旧调用：资源管理等页面要求「任意管理员」 */
export function ensureAdminAccess(options) {
  return check(options).then(() => canAccessRole(ROLE.SCHOOL_ADMIN, role.value))
}

/** 导航过滤：按 item.requiresRole 计算可见性（纯函数，便于单测） */
export function filterNavGroups(groups, currentRole) {
  return (groups || [])
    .map((group) => ({
      ...group,
      items: (group.items || []).filter(
        (item) => !item.requiresRole || canAccessRole(item.requiresRole, currentRole),
      ),
    }))
    .filter((group) => group.items.length)
}

export function useAdminAccess() {
  return {
    role: computed(() => role.value),
    isAdmin: computed(() => canAccessRole(ROLE.SCHOOL_ADMIN, role.value)),
    isSchoolAdmin: computed(() => role.value === ROLE.SCHOOL_ADMIN),
    isSuperAdmin: computed(() => role.value === ROLE.SUPER_ADMIN),
    checking: computed(() => checking.value),
    canAccess: (required) => canAccessRole(required, role.value),
    checkAdminAccess: check,
    refreshRole: () => check({ force: true }),
  }
}
