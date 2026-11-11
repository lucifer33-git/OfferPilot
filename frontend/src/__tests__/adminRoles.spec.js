/**
 * 三档角色：模型、导航可见性、管理员判定
 * -------------------------------------------------
 * 覆盖用户要求：SUPER_ADMIN 全部可见、SCHOOL_ADMIN 部分可见、USER 不可见。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/api/profile', () => ({
  getMyProfile: vi.fn(),
}))

import { getMyProfile } from '@/api/profile'
import { filterNavGroups, useAdminAccess } from '@/composables/useAdminAccess'
import { NAV_GROUPS } from '@/constants/nav'
import { ROLE, canAccessRole, normalizeRole, roleLabel } from '@/constants/roles'

const TOKEN_KEY = 'offerpilot_token'
const USER_KEY = 'offerpilot_user'

function adminRouteNames(role) {
  const groups = filterNavGroups(NAV_GROUPS, role)
  return groups
    .flatMap((group) => group.items)
    .filter((item) => item.requiresRole)
    .map((item) => item.routeName)
}

function loginWithToken(token, cachedUser) {
  localStorage.setItem(TOKEN_KEY, token)
  if (cachedUser) localStorage.setItem(USER_KEY, JSON.stringify(cachedUser))
}

beforeEach(() => {
  localStorage.clear()
  getMyProfile.mockReset()
  vi.clearAllMocks()
})

describe('角色归一化', () => {
  it('三档角色原样保留，未知值与空值按无权限处理', () => {
    expect(normalizeRole('USER')).toBe(ROLE.USER)
    expect(normalizeRole('school_admin')).toBe(ROLE.SCHOOL_ADMIN)
    expect(normalizeRole('SUPER_ADMIN')).toBe(ROLE.SUPER_ADMIN)
    expect(normalizeRole('AUDITOR')).toBe('')
    expect(normalizeRole('')).toBe('')
    expect(normalizeRole(null)).toBe('')
  })

  it('历史 ADMIN 兼容为超级管理员', () => {
    expect(normalizeRole('ADMIN')).toBe(ROLE.SUPER_ADMIN)
    expect(roleLabel('ADMIN')).toBe('超级管理员')
  })

  it('权限等级满足「不低于」语义', () => {
    expect(canAccessRole(ROLE.USER, ROLE.USER)).toBe(true)
    expect(canAccessRole(ROLE.SCHOOL_ADMIN, ROLE.USER)).toBe(false)
    expect(canAccessRole(ROLE.SCHOOL_ADMIN, ROLE.SCHOOL_ADMIN)).toBe(true)
    expect(canAccessRole(ROLE.SUPER_ADMIN, ROLE.SCHOOL_ADMIN)).toBe(false)
    expect(canAccessRole(ROLE.SUPER_ADMIN, ROLE.SUPER_ADMIN)).toBe(true)
    expect(canAccessRole(ROLE.SUPER_ADMIN, '')).toBe(false)
  })
})

describe('侧栏可见性', () => {
  it('SUPER_ADMIN 可见资源管理、反馈管理、内容审核、管理员管理与平台算力', () => {
    expect(adminRouteNames(ROLE.SUPER_ADMIN)).toEqual([
      'admin-resources',
      'admin-feedback',
      'admin-moderation',
      'admin-users',
      'admin-platform-ai',
    ])
  })

  it('SCHOOL_ADMIN 可见资源、反馈与内容审核，但看不到管理员管理与平台算力', () => {
    const routes = adminRouteNames(ROLE.SCHOOL_ADMIN)
    expect(routes).toContain('admin-resources')
    expect(routes).toContain('admin-feedback')
    expect(routes).toContain('admin-moderation')
    expect(routes).not.toContain('admin-users')
    expect(routes).not.toContain('admin-platform-ai')
  })

  it('USER 看不到任何管理入口，但反馈页入口始终可见', () => {
    expect(adminRouteNames(ROLE.USER)).toEqual([])
    const groups = filterNavGroups(NAV_GROUPS, ROLE.USER)
    const routeNames = groups.flatMap((group) => group.items.map((item) => item.routeName))
    expect(routeNames).toContain('feedback')
  })
})

describe('useAdminAccess 判定来源', () => {
  it('以 /users/me 的 role 为准：SUPER_ADMIN', async () => {
    loginWithToken('token-super', null)
    getMyProfile.mockResolvedValue({ role: 'SUPER_ADMIN' })

    const access = useAdminAccess()
    await access.checkAdminAccess({ force: true })

    expect(access.role.value).toBe(ROLE.SUPER_ADMIN)
    expect(access.isSuperAdmin.value).toBe(true)
    expect(access.isAdmin.value).toBe(true)
    expect(access.canAccess(ROLE.SUPER_ADMIN)).toBe(true)
  })

  it('SCHOOL_ADMIN 只满足学校级要求', async () => {
    loginWithToken('token-school', null)
    getMyProfile.mockResolvedValue({ role: 'SCHOOL_ADMIN' })

    const access = useAdminAccess()
    await access.checkAdminAccess({ force: true })

    expect(access.isSchoolAdmin.value).toBe(true)
    expect(access.isSuperAdmin.value).toBe(false)
    expect(access.canAccess(ROLE.SCHOOL_ADMIN)).toBe(true)
    expect(access.canAccess(ROLE.SUPER_ADMIN)).toBe(false)
  })

  it('USER 不满足任何管理要求', async () => {
    loginWithToken('token-user', null)
    getMyProfile.mockResolvedValue({ role: 'USER' })

    const access = useAdminAccess()
    await access.checkAdminAccess({ force: true })

    expect(access.isAdmin.value).toBe(false)
    expect(access.canAccess(ROLE.SCHOOL_ADMIN)).toBe(false)
  })

  it('接口缺 role 时用登录响应缓存兜底', async () => {
    loginWithToken('token-cached', { role: 'SCHOOL_ADMIN' })
    getMyProfile.mockResolvedValue({ nickname: '演示用户', status: 'ACTIVE' })

    const access = useAdminAccess()
    await access.checkAdminAccess({ force: true })

    expect(access.role.value).toBe(ROLE.SCHOOL_ADMIN)
    expect(access.isAdmin.value).toBe(true)
  })

  it('接口与缓存都缺 role 时 fail-closed', async () => {
    loginWithToken('token-missing', { nickname: '演示用户' })
    getMyProfile.mockResolvedValue({ nickname: '演示用户', status: 'ACTIVE' })

    const access = useAdminAccess()
    await access.checkAdminAccess({ force: true })

    expect(access.role.value).toBe('')
    expect(access.isAdmin.value).toBe(false)
  })

  it('接口失败时仍可用缓存中的 role 救回管理员', async () => {
    loginWithToken('token-fallback', { role: 'SUPER_ADMIN' })
    getMyProfile.mockRejectedValue(new Error('network'))

    const access = useAdminAccess()
    await access.checkAdminAccess({ force: true })

    expect(access.role.value).toBe(ROLE.SUPER_ADMIN)
    expect(access.isSuperAdmin.value).toBe(true)
  })
})
