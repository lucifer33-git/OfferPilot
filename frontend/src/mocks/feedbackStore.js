/**
 * 反馈 Mock 数据（DEV ONLY）
 * -------------------------------------------------
 * 仅用于本地联调：字段与 `api/feedback.js` 的归一化保持一致（snake_case）。
 * 刷新页面后仍保留本次会话内的提交与状态变更。
 */

const STORAGE_KEY = 'offerpilot_feedback_mock'

const SEED = [
  {
    id: 'FB-1001',
    type: 'BUG',
    content: '学习规划详情页在窄屏下表格横向溢出，右侧按钮被裁掉。',
    contact: '13800138000',
    page_path: '/study-plan',
    status: 'NEW',
    school_key: 'SUFE',
    school_name: '上海财经大学',
    created_at: '2026-11-05T10:20:00+08:00',
    updated_at: '2026-11-05T10:20:00+08:00',
    handler_note: '',
  },
  {
    id: 'FB-1002',
    type: 'CONTENT',
    content: '岗位报告里的技能要求把“熟悉 SQL”写成了“熟悉 SQ L”，疑似排版问题。',
    contact: '',
    page_path: '/job-report',
    status: 'PROCESSING',
    school_key: 'BUPT',
    school_name: '北京邮电大学',
    created_at: '2026-11-04T16:40:00+08:00',
    updated_at: '2026-11-05T09:00:00+08:00',
    handler_note: '已复现，正在修正文案。',
  },
  {
    id: 'FB-1003',
    type: 'FEATURE',
    content: '希望简历导出前能预览 PDF，避免下载后才发现排版问题。',
    contact: 'student@example.com',
    page_path: '/resume',
    status: 'RESOLVED',
    school_key: 'WHUT',
    school_name: '武汉理工大学',
    created_at: '2026-11-02T09:10:00+08:00',
    updated_at: '2026-11-03T14:20:00+08:00',
    handler_note: '已纳入下一版计划。',
  },
]

let items = null
let nextId = 1004

function load() {
  if (items) return items
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY)
    items = raw ? JSON.parse(raw) : SEED.map((item) => ({ ...item }))
  } catch {
    items = SEED.map((item) => ({ ...item }))
  }
  return items
}

function save() {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(load()))
  } catch {
    // 隐私模式等场景忽略持久化失败
  }
}

function pageParams(url) {
  const page = Math.max(Number(url.searchParams.get('page')) || 1, 1)
  const pageSize = Math.max(Number(url.searchParams.get('page_size')) || 10, 1)
  return { page, pageSize }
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

export function createFeedback(body = {}) {
  const now = new Date().toISOString()
  const item = {
    id: `FB-${nextId++}`,
    type: body.type || 'OTHER',
    content: body.content || '',
    contact: body.contact || '',
    page_path: body.page_path || '',
    status: 'NEW',
    school_key: 'SUFE',
    school_name: '上海财经大学',
    created_at: now,
    updated_at: now,
    handler_note: '',
  }
  load().unshift(item)
  save()
  return item
}

export function listMine(url) {
  const params = pageParams(url)
  return pageResult(load(), params)
}

export function listAdmin(url) {
  const params = pageParams(url)
  const status = url.searchParams.get('status') || ''
  const list = status ? load().filter((item) => item.status === status) : load()
  return pageResult(list, params)
}

export function updateStatus(id, body = {}) {
  const target = load().find((item) => item.id === String(id))
  if (!target) return null
  target.status = body.status || target.status
  if (body.note) target.handler_note = body.note
  target.updated_at = new Date().toISOString()
  save()
  return target
}

export function resetFeedbackMock() {
  items = null
  sessionStorage.removeItem(STORAGE_KEY)
}
