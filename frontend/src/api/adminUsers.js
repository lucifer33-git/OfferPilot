/**
 * 管理员账号接口适配层（仅 SUPER_ADMIN）
 * -------------------------------------------------
 * 契约以 `backend/docs/api/36-admin-roles.md` 与 `backend/app/routers/admin.py` 为准：
 * - GET    /admin/admins              管理员列表（school_code / 分页，仅返回管理员账号）
 * - PUT    /admin/admins/{student_id} 授予 / 变更角色（role 只能 SCHOOL_ADMIN / SUPER_ADMIN）
 * - DELETE /admin/admins/{student_id} 撤销管理员（降为 USER）
 *
 * 列表中的 student_id 是后端脱敏值，不能用于撤销；撤销需输入完整学号。
 * 权限、最后一个超管等约束以后端为准，前端只做提示与二次确认。
 */
import { identifySchool, schoolDisplayName } from '@/constants/schools'
import { normalizeRole, roleLabel } from '@/constants/roles'
import { request } from './client'

const ADMINS_PATH = import.meta.env.VITE_ADMIN_ADMINS_PATH || '/admin/admins'

export function normalizeAdminUser(item) {
  if (!item || typeof item !== 'object') return null
  const role = normalizeRole(item.role)
  const schoolKey = identifySchool(
    item.school_code ?? item.schoolCode ?? item.school_key ?? item.schoolKey ?? item.school_name,
  )
  return {
    id: String(item.id ?? item.user_id ?? item.userId ?? ''),
    // 后端返回脱敏学号（如 20****91），仅用于展示
    studentId: String(item.student_id ?? item.studentId ?? ''),
    nickname: String(item.nickname ?? item.name ?? ''),
    role,
    roleLabel: role ? roleLabel(role) : '未知角色',
    schoolKey,
    schoolName: schoolDisplayName(schoolKey, item.school_name ?? item.schoolName ?? ''),
    status: String(item.status ?? ''),
    createdAt: item.created_at ?? item.createdAt ?? '',
  }
}

function normalizePage(data, fallbackPageSize = 10) {
  const payload = data || {}
  const items = (Array.isArray(payload.items) ? payload.items : [])
    .map(normalizeAdminUser)
    .filter(Boolean)
  return {
    items,
    total: Number(payload.total ?? payload.total_count ?? items.length) || 0,
    page: Number(payload.page ?? 1) || 1,
    pageSize: Number(payload.page_size ?? payload.pageSize ?? fallbackPageSize) || fallbackPageSize,
  }
}

/**
 * 管理员列表；后端只支持 school_code 筛选，keyword / role 筛选由页面自行处理。
 */
export async function listAdminUsers({ schoolCode = '', page = 1, pageSize = 20 } = {}) {
  const data = await request(ADMINS_PATH, {
    params: {
      school_code: String(schoolCode || '').trim() || undefined,
      page,
      page_size: pageSize,
    },
  })
  return normalizePage(data, pageSize)
}

/**
 * 按完整学号授予 / 变更管理员角色。
 * @param {{ studentId: string, role: string, schoolCode?: string }} payload
 */
export async function setAdminRole({ studentId, role, schoolCode = '' }) {
  const normalizedRole = normalizeRole(role)
  const body = { role: normalizedRole }
  if (normalizedRole === 'SCHOOL_ADMIN') {
    body.school_code = String(schoolCode || '').trim()
  }
  const data = await request(`${ADMINS_PATH}/${encodeURIComponent(String(studentId || '').trim())}`, {
    method: 'PUT',
    body,
  })
  return normalizeAdminUser(data?.user ?? data)
}

/** 撤销管理员身份（后端 DELETE，降为 USER）；需完整学号 */
export async function revokeAdminRole(studentId) {
  const data = await request(`${ADMINS_PATH}/${encodeURIComponent(String(studentId || '').trim())}`, {
    method: 'DELETE',
  })
  return normalizeAdminUser(data?.user ?? data)
}

/** 管理端错误 → 具体原因（与后端错误码表对齐） */
export const ADMIN_USER_ERROR_MESSAGES = Object.freeze({
  10001: '提交内容不符合要求，请检查学号、角色与学校',
  30002: '该学号尚未注册，无法授予管理员',
  20008: '仅超级管理员可执行该操作',
  90003: '不能降级或撤销最后一个超级管理员',
})

export function describeAdminUserError(error) {
  if (!error) return '操作失败，请稍后重试'
  if (error.code === 0) return error.message || '网络异常，请检查网络后重试'
  const mapped = ADMIN_USER_ERROR_MESSAGES[error.code]
  if (mapped) return mapped
  const text = String(error.message || '')
  if (/最后一个|last\s*super/i.test(text)) return ADMIN_USER_ERROR_MESSAGES[90003]
  if (/尚未注册|not\s*found/i.test(text)) return ADMIN_USER_ERROR_MESSAGES[30002]
  return text || '操作失败，请稍后重试'
}
