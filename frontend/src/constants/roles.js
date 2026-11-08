/**
 * 角色模型（前端唯一来源）
 * -------------------------------------------------
 * 后端将提供三档角色：USER / SCHOOL_ADMIN / SUPER_ADMIN。
 * 契约定稿前的兼容约定，集中在本文件，其他模块不得自行判断角色字符串：
 * - 历史值 `ADMIN` 归一为 `SUPER_ADMIN`，避免旧令牌/旧数据把超管挡在门外；
 * - 未知角色一律按「无权限」处理（fail-closed），不猜测新枚举；
 * - 角色字段只认 `role`，`status` 仍表示账号生命周期，不参与权限判断。
 */

export const ROLE = Object.freeze({
  USER: 'USER',
  SCHOOL_ADMIN: 'SCHOOL_ADMIN',
  SUPER_ADMIN: 'SUPER_ADMIN',
})

export const ROLE_LABELS = Object.freeze({
  [ROLE.USER]: '普通用户',
  [ROLE.SCHOOL_ADMIN]: '学校管理员',
  [ROLE.SUPER_ADMIN]: '超级管理员',
})

/** 下拉选项（授予/变更角色用） */
export const ROLE_OPTIONS = Object.freeze(
  Object.values(ROLE).map((value) => ({ value, label: ROLE_LABELS[value] })),
)

/** 旧版单档管理员 → 超管；待后端完成迁移后可删除该别名 */
const LEGACY_ROLE_ALIASES = Object.freeze({
  ADMIN: ROLE.SUPER_ADMIN,
})

/** 权限等级：数值越大权限越高；未知角色为 -1（fail-closed） */
const ROLE_RANK = Object.freeze({
  [ROLE.USER]: 0,
  [ROLE.SCHOOL_ADMIN]: 1,
  [ROLE.SUPER_ADMIN]: 2,
})

const KNOWN_ROLES = new Set(Object.values(ROLE))

/** 归一化角色字符串；未知值返回空串，调用方按无权限处理 */
export function normalizeRole(value) {
  const raw = String(value ?? '').trim().toUpperCase()
  if (!raw) return ''
  const aliased = LEGACY_ROLE_ALIASES[raw] || raw
  return KNOWN_ROLES.has(aliased) ? aliased : ''
}

/** 从用户对象读取归一化角色；只认 `role` 字段 */
export function getUserRole(user) {
  if (!user || typeof user !== 'object') return ''
  return normalizeRole(user.role)
}

export function roleRank(role) {
  const normalized = normalizeRole(role)
  return normalized ? ROLE_RANK[normalized] : -1
}

/**
 * 是否满足某个最低角色要求。
 * @param {string} required 'USER' | 'SCHOOL_ADMIN' | 'SUPER_ADMIN'
 * @param {string} role 当前角色
 */
export function canAccessRole(required, role) {
  if (!required) return true
  const need = roleRank(required)
  if (need < 0) return false
  return roleRank(role) >= need
}

/** 任意管理员（学校管理员或超级管理员） */
export function isAdminUser(user) {
  return roleRank(getUserRole(user)) >= ROLE_RANK[ROLE.SCHOOL_ADMIN]
}

export function isSuperAdminUser(user) {
  return getUserRole(user) === ROLE.SUPER_ADMIN
}

export function isSchoolAdminUser(user) {
  return getUserRole(user) === ROLE.SCHOOL_ADMIN
}

export function roleLabel(role) {
  return ROLE_LABELS[normalizeRole(role)] || '未知角色'
}
