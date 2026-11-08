/**
 * 管理员账号 Mock 数据（DEV ONLY）
 * -------------------------------------------------
 * 字段与 `api/adminUsers.js` 的归一化保持一致（snake_case）。
 * 仅用于本地验证三档角色的列表 / 授予 / 撤销交互，权限判断仍由前端角色模型演示。
 */

const SEED = [
  {
    id: 'mock-user-001',
    student_id: '2025111191',
    nickname: '演示管理员',
    role: 'SUPER_ADMIN',
    school_key: 'SUFE',
    school_name: '上海财经大学',
    status: 'ACTIVE',
    created_at: '2026-10-01T00:00:00Z',
  },
  {
    id: 'mock-user-002',
    student_id: '2025300001',
    nickname: '上财管理员',
    role: 'SCHOOL_ADMIN',
    school_key: 'SUFE',
    school_name: '上海财经大学',
    status: 'ACTIVE',
    created_at: '2026-10-12T00:00:00Z',
  },
  {
    id: 'mock-user-003',
    student_id: '2025190001',
    nickname: '北邮管理员',
    role: 'SCHOOL_ADMIN',
    school_key: 'BUPT',
    school_name: '北京邮电大学',
    status: 'ACTIVE',
    created_at: '2026-10-20T00:00:00Z',
  },
  {
    id: 'mock-user-004',
    student_id: '2025112345',
    nickname: '普通同学',
    role: 'USER',
    school_key: 'SUFE',
    school_name: '上海财经大学',
    status: 'ACTIVE',
    created_at: '2026-11-01T00:00:00Z',
  },
]

let items = null

function load() {
  if (!items) items = SEED.map((item) => ({ ...item }))
  return items
}

function pageParams(url) {
  const page = Math.max(Number(url.searchParams.get('page')) || 1, 1)
  const pageSize = Math.max(Number(url.searchParams.get('page_size')) || 10, 1)
  return { page, pageSize }
}

export function listUsers(url) {
  const keyword = (url.searchParams.get('keyword') || '').trim()
  const role = (url.searchParams.get('role') || '').trim().toUpperCase()
  const schoolCode = (url.searchParams.get('school_code') || '').trim().toUpperCase()
  const list = load().filter((item) => {
    if (schoolCode && item.school_key !== schoolCode) return false
    if (role && item.role !== role) return false
    if (keyword && !item.student_id.includes(keyword) && !item.nickname.includes(keyword)) {
      return false
    }
    return true
  })
  return pageResult(list, pageParams(url))
}

function pageResult(list, { page, pageSize }) {
  const start = (page - 1) * pageSize
  return {
    items: list.slice(start, start + pageSize),
    total: list.length,
    page,
    page_size: pageSize,
  }
}

const SCHOOL_NAMES = {
  SUFE: '上海财经大学',
  BUPT: '北京邮电大学',
  WHUT: '武汉理工大学',
}

export function assignRole(body = {}) {
  const studentId = String(body.student_id || '').trim()
  const role = String(body.role || 'USER').toUpperCase()
  const schoolKey = String(body.school_code || body.school_key || '').toUpperCase()

  let target = load().find((item) => item.student_id === studentId)
  if (!target) {
    target = {
      id: `mock-user-${load().length + 1}`,
      student_id: studentId,
      nickname: '待完善',
      role,
      school_key: schoolKey,
      school_name: SCHOOL_NAMES[schoolKey] || '',
      status: 'ACTIVE',
      created_at: new Date().toISOString(),
    }
    load().push(target)
  }

  target.role = role
  target.school_key = role === 'USER' ? '' : schoolKey
  target.school_name = role === 'USER' ? '' : SCHOOL_NAMES[schoolKey] || ''
  return target
}

export function updateRole(id, body = {}) {
  const target = load().find((item) => item.id === String(id))
  if (!target) return null
  const role = String(body.role || 'USER').toUpperCase()
  const schoolKey = String(body.school_code || body.school_key || '').toUpperCase()
  target.role = role
  target.school_key = role === 'USER' ? '' : schoolKey || target.school_key
  target.school_name = role === 'USER' ? '' : SCHOOL_NAMES[target.school_key] || ''
  return target
}

export function revokeRole(studentId) {
  const target = load().find((item) => item.student_id === String(studentId))
  if (!target) return null
  target.role = 'USER'
  target.school_key = ''
  target.school_name = ''
  return target
}

export function resetAdminUsersMock() {
  items = null
}
