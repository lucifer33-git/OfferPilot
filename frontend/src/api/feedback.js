/**
 * 用户反馈接口适配层
 * -------------------------------------------------
 * 契约以 `backend/docs/api/37-feedback.md` 与 `backend/app/routers/feedback.py` 为准：
 * - POST   /feedback                    提交（游客可提交，登录用户带 Bearer）
 * - GET    /feedback/mine               我的反馈（登录用户）
 * - GET    /admin/feedback              管理端列表（SCHOOL_ADMIN 本校 / SUPER_ADMIN 全部）
 * - PATCH  /admin/feedback/{id}         处理状态变更
 *
 * 页面不直接读取后端状态/类型原值，统一走本文件的归一化与文案表。
 */
import { identifySchool, schoolDisplayName } from '@/constants/schools'
import { request } from './client'

const SUBMIT_PATH = import.meta.env.VITE_FEEDBACK_PATH || '/feedback'
const MINE_PATH = import.meta.env.VITE_MY_FEEDBACK_PATH || '/feedback/mine'
const ADMIN_PATH = import.meta.env.VITE_ADMIN_FEEDBACK_PATH || '/admin/feedback'

/** 类型值与后端枚举一致：FEATURE_SUGGESTION / PROBLEM_REPORT / CONTENT_CORRECTION / OTHER */
export const FEEDBACK_TYPES = Object.freeze([
  { value: 'FEATURE_SUGGESTION', label: '功能建议' },
  { value: 'PROBLEM_REPORT', label: 'Bug 反馈' },
  { value: 'CONTENT_CORRECTION', label: '内容纠错' },
  { value: 'OTHER', label: '其他' },
])

const TYPE_ALIASES = Object.freeze({
  FEATURE_SUGGESTION: 'FEATURE_SUGGESTION',
  FEATURE_REQUEST: 'FEATURE_SUGGESTION',
  FEATURE: 'FEATURE_SUGGESTION',
  SUGGESTION: 'FEATURE_SUGGESTION',
  PROBLEM_REPORT: 'PROBLEM_REPORT',
  BUG_REPORT: 'PROBLEM_REPORT',
  BUG: 'PROBLEM_REPORT',
  ISSUE: 'PROBLEM_REPORT',
  PROBLEM: 'PROBLEM_REPORT',
  CONTENT_CORRECTION: 'CONTENT_CORRECTION',
  CONTENT_ERROR: 'CONTENT_CORRECTION',
  CORRECTION: 'CONTENT_CORRECTION',
  CONTENT: 'CONTENT_CORRECTION',
  OTHER: 'OTHER',
})

const TYPE_LABELS = Object.freeze(
  Object.fromEntries(FEEDBACK_TYPES.map((item) => [item.value, item.label])),
)

/** 反馈处理状态（后端契约固定为四态） */
export const FEEDBACK_STATUS = Object.freeze({
  NEW: 'NEW',
  PROCESSING: 'PROCESSING',
  RESOLVED: 'RESOLVED',
  CLOSED: 'CLOSED',
})

export const FEEDBACK_STATUS_LABELS = Object.freeze({
  NEW: '待处理',
  PROCESSING: '处理中',
  RESOLVED: '已解决',
  CLOSED: '已关闭',
})

export const FEEDBACK_STATUS_OPTIONS = Object.freeze(
  Object.values(FEEDBACK_STATUS).map((value) => ({
    value,
    label: FEEDBACK_STATUS_LABELS[value],
  })),
)

export const FEEDBACK_CONTENT_MIN = 5
export const FEEDBACK_CONTENT_MAX = 2000
export const FEEDBACK_CONTACT_MAX = 120

export function normalizeFeedbackType(value) {
  const raw = String(value ?? '').trim().toUpperCase()
  return TYPE_ALIASES[raw] || 'OTHER'
}

export function normalizeFeedbackStatus(value) {
  const raw = String(value ?? '').trim().toUpperCase()
  return Object.prototype.hasOwnProperty.call(FEEDBACK_STATUS_LABELS, raw)
    ? raw
    : FEEDBACK_STATUS.NEW
}

export function feedbackTypeLabel(value) {
  return TYPE_LABELS[normalizeFeedbackType(value)]
}

export function feedbackStatusLabel(value) {
  return FEEDBACK_STATUS_LABELS[normalizeFeedbackStatus(value)]
}

/** 归一化单条反馈；列表、详情、提交回执共用 */
export function normalizeFeedbackItem(item) {
  if (!item || typeof item !== 'object') return null

  const schoolKey = identifySchool(
    item.school_key ?? item.schoolKey ?? item.school_code ?? item.schoolCode ?? item.school_name,
  )
  const type = normalizeFeedbackType(item.type ?? item.category ?? item.feedback_type)
  const status = normalizeFeedbackStatus(item.status ?? item.state)

  return {
    id: String(item.id ?? item.feedback_id ?? item.feedbackId ?? ''),
    type,
    typeLabel: String(item.type_label ?? item.typeLabel ?? '').trim() || feedbackTypeLabel(type),
    content: String(item.content ?? item.description ?? item.detail ?? '').trim(),
    contact: String(item.contact ?? item.contact_info ?? item.contactInfo ?? '').trim(),
    pagePath: String(
      item.page_path ?? item.pagePath ?? item.source_path ?? item.sourcePath ?? '',
    ).trim(),
    status,
    statusLabel:
      String(item.status_label ?? item.statusLabel ?? '').trim() || feedbackStatusLabel(status),
    schoolKey,
    schoolName: schoolDisplayName(schoolKey, item.school_name ?? item.schoolName ?? ''),
    createdAt: item.created_at ?? item.createdAt ?? '',
    updatedAt: item.updated_at ?? item.updatedAt ?? '',
    handlerNote: String(item.handler_note ?? item.handle_note ?? item.note ?? '').trim(),
  }
}

function normalizePage(data, fallbackPageSize = 10) {
  const payload = data || {}
  const items = (Array.isArray(payload.items) ? payload.items : [])
    .map(normalizeFeedbackItem)
    .filter(Boolean)
  return {
    items,
    total: Number(payload.total ?? payload.total_count ?? items.length) || 0,
    page: Number(payload.page ?? 1) || 1,
    pageSize: Number(payload.page_size ?? payload.pageSize ?? fallbackPageSize) || fallbackPageSize,
  }
}

/** 提交反馈；返回归一化回执（含 id，可用于展示单号） */
export async function submitFeedback({ type, content, contact = '', pagePath = '' }) {
  const data = await request(SUBMIT_PATH, {
    method: 'POST',
    // 字段名与后端 snake_case 对齐；契约定稿后只需改这里
    body: {
      type: normalizeFeedbackType(type),
      content: String(content || '').trim(),
      contact: String(contact || '').trim(),
      page_path: String(pagePath || '').trim(),
    },
  })
  return normalizeFeedbackItem(data?.feedback ?? data)
}

/** 我的反馈列表（登录用户） */
export async function listMyFeedback({ page = 1, pageSize = 10 } = {}) {
  const data = await request(MINE_PATH, { params: { page, page_size: pageSize } })
  return normalizePage(data, pageSize)
}

/** 管理端列表：状态 / 分页；学校范围由后端按当前角色收敛，前端不传 school */
export async function listFeedback({ status = '', page = 1, pageSize = 10 } = {}) {
  const data = await request(ADMIN_PATH, {
    params: { status: status || undefined, page, page_size: pageSize },
  })
  return normalizePage(data, pageSize)
}

/** 处理状态变更；后端请求体只接受 status */
export async function updateFeedbackStatus(id, status) {
  const data = await request(`${ADMIN_PATH}/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: { status: normalizeFeedbackStatus(status) },
  })
  return normalizeFeedbackItem(data?.feedback ?? data)
}

/** 错误码 → 具体原因（与后端错误码表对齐） */
export const FEEDBACK_ERROR_MESSAGES = Object.freeze({
  10001: '提交内容不符合要求，请检查类型与内容长度',
  10004: '提交过于频繁，请稍后再试',
  11001: '提交内容疑似垃圾信息，请修改后重试',
  11002: '相同联系方式短时间重复提交，请勿重复操作',
  10002: '反馈不存在或已被删除',
  40101: '登录状态已失效，请重新登录后再提交',
})

/** 提交失败的具体原因（不统一为「提交失败」） */
export function describeFeedbackError(error) {
  if (!error) return '提交失败，请稍后重试'
  if (error.code === 0) {
    return error.message || '网络异常，请检查网络后重试'
  }
  const mapped = FEEDBACK_ERROR_MESSAGES[error.code]
  if (mapped) return mapped
  return error.message || '提交失败，请稍后重试'
}
