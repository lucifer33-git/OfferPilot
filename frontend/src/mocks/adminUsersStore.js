/**
 * 管理员账号 Mock 数据（DEV ONLY）
 * -------------------------------------------------
 * 字段与 `api/adminUsers.js` 的归一化保持一致（snake_case）。
 * 仅用于本地验证三档角色的列表 / 授予 / 撤销交互，权限判断仍由前端角色模型演示。
 */

const SEED = [
  {
    id: 'mock-user-001',
    phone: '13800138000',
    nickname: '演示管理员',
    role: 'SUPER_ADMIN',
    status: 'ACTIVE',
    created_at: '2026-10-01T00:00:00Z',
  },
  {
    id: 'mock-user-002',
    phone: '13900139000',
    nickname: '演示管理员',
    role: 'SCHOOL_ADMIN',
    status: 'ACTIVE',
    created_at: '2026-10-12T00:00:00Z',
  },
  {
    id: 'mock-user-003',
    phone: '13700137000',
    nickname: '运营同学',
    role: 'SCHOOL_ADMIN',
    status: 'ACTIVE',
    created_at: '2026-10-20T00:00:00Z',
  },
  {
    id: 'mock-user-004',
    phone: '13600136000',
    nickname: '普通同学',
    role: 'USER',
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
  const list = load().filter((item) => {
    if (role && item.role !== role) return false
    if (keyword && !item.phone.includes(keyword) && !item.nickname.includes(keyword)) {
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

export function assignRole(body = {}) {
  const phone = String(body.phone || '').trim()
  const role = String(body.role || 'USER').toUpperCase()

  let target = load().find((item) => item.phone === phone)
  if (!target) {
    target = {
      id: `mock-user-${load().length + 1}`,
      phone,
      nickname: '待完善',
      role,
      status: 'ACTIVE',
      created_at: new Date().toISOString(),
    }
    load().push(target)
  }

  target.role = role
  return target
}

export function updateRole(id, body = {}) {
  const target = load().find((item) => item.id === String(id))
  if (!target) return null
  target.role = String(body.role || 'USER').toUpperCase()
  return target
}

export function revokeRole(phone) {
  const target = load().find((item) => item.phone === String(phone))
  if (!target) return null
  target.role = 'USER'
  return target
}

export function resetAdminUsersMock() {
  items = null
}
