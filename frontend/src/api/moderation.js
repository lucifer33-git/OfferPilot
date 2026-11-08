/**
 * 管理端内容审核接口（`/api/v1/admin/moderation/**`）
 * -------------------------------------------------
 * 契约见 `backend/docs/api/02-admin-api.md` 第 7 章：
 * - 队列按提交时间升序，`status` 只接受 `PENDING / PUBLISHED / REMOVED`；
 * - 驳回（REJECT）与隐藏（HIDE）最终都是 `REMOVED`，靠 `review.action` 区分；
 * - 处置 `PATCH` 返回成功信封，状态冲突为 `409 / 80008`。
 * 页面只消费本文件归一化后的模型。
 */
import { request } from './client'

/** 内容类型 → 接口路径 */
const CONTENT_PATHS = {
  POST: 'posts',
  COMMENT: 'comments',
}

/** 处置动作 → 目标状态（仅用于前端状态标签与按钮显隐） */
export const REVIEW_ACTIONS = Object.freeze({
  APPROVE: { label: '通过', status: 'PUBLISHED' },
  REJECT: { label: '驳回', status: 'REMOVED' },
  HIDE: { label: '隐藏', status: 'REMOVED' },
})

/** 状态筛选项：驳回 / 隐藏是 REMOVED 的细分，前端按 review.action 过滤 */
export const MODERATION_STATUS_FILTERS = Object.freeze([
  { value: 'PENDING', label: '待审', status: 'PENDING' },
  { value: 'PUBLISHED', label: '已通过', status: 'PUBLISHED' },
  { value: 'REJECT', label: '已驳回', status: 'REMOVED' },
  { value: 'HIDE', label: '已隐藏', status: 'REMOVED' },
])

export const MODERATION_STATUS_LABELS = Object.freeze({
  PENDING: '待审',
  PUBLISHED: '已通过',
  REMOVED: '已处置',
})

/** 常见审核原因码（契约 6.3）；模型返回的其它码原样展示 */
export const REASON_CODE_LABELS = Object.freeze({
  OK: '通过',
  RULE_EMPTY: '内容为空或过短',
  RULE_PII: '包含手机号、邮箱、身份证或疑似学号',
  RULE_LINK: '外链数量超过 2 个',
  FRAUD: '疑似诈骗 / 刷单 / 代写代考',
  ABUSE: '辱骂或人身威胁',
  SEXUAL: '色情或低俗交易',
  ILLEGAL: '疑似违法交易',
  AD: '疑似广告或引流',
})

export function describeReasonCode(code) {
  if (!code) return ''
  return REASON_CODE_LABELS[code] || code
}

/** 队列：`GET /admin/moderation/{posts|comments}` */
export async function listModerationQueue(contentType, options = {}) {
  const path = CONTENT_PATHS[contentType]
  if (!path) throw new Error(`未知内容类型：${contentType}`)
  const data = await request(`/admin/moderation/${path}`, {
    params: {
      status: options.status || 'PENDING',
      reason_code: options.reasonCode || undefined,
      school_code: options.schoolCode || undefined,
      page: options.page || 1,
      page_size: options.pageSize || 10,
    },
  })
  return {
    items: Array.isArray(data?.items) ? data.items.map(normalizeQueueItem) : [],
    page: data?.page ?? options.page ?? 1,
    pageSize: data?.page_size ?? options.pageSize ?? 10,
    total: data?.total ?? 0,
    hasNext: Boolean(data?.has_next),
  }
}

/** 处置：`PATCH /admin/moderation/{posts|comments}/{id}` */
export async function reviewModerationItem(contentType, id, { action, reason = '' } = {}) {
  const path = CONTENT_PATHS[contentType]
  if (!path) throw new Error(`未知内容类型：${contentType}`)
  return request(`/admin/moderation/${path}/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: { action, reason: reason.trim() },
  })
}

function normalizeAuthor(author) {
  return {
    studentId: author?.student_id || '',
    nickname: author?.nickname || '匿名用户',
    schoolCode: author?.school_code || '',
    schoolName: author?.school_name || author?.school_code || '',
  }
}

function normalizeModeration(moderation) {
  if (!moderation) return null
  return {
    decision: moderation.decision || '',
    reasonCode: moderation.reason_code || '',
    reasonText: moderation.reason_text || '',
    source: moderation.source || '',
    model: moderation.model || '',
    errorKind: moderation.error_kind || '',
    createdAt: moderation.created_at || '',
  }
}

function normalizeReview(review) {
  if (!review) return null
  return {
    action: review.action || '',
    reason: review.reason || '',
    reviewedAt: review.reviewed_at || '',
  }
}

function normalizeQueueItem(item) {
  return {
    contentType: item?.content_type || '',
    id: item?.id || '',
    status: item?.status || 'PENDING',
    title: item?.title || '',
    excerpt: item?.excerpt || '',
    postId: item?.post_id || '',
    postTitle: item?.post_title || '',
    author: normalizeAuthor(item?.author),
    moderation: normalizeModeration(item?.moderation),
    review: normalizeReview(item?.review),
    createdAt: item?.created_at || '',
  }
}

/** 驳回 / 隐藏的结果文案；未处置时为「待审」 */
export function describeStatusLabel(item) {
  if (!item) return ''
  if (item.status === 'REMOVED') {
    if (item.review?.action === 'HIDE') return '已隐藏'
    if (item.review?.action === 'REJECT') return '已驳回'
    return '已处置'
  }
  return MODERATION_STATUS_LABELS[item.status] || item.status
}

/** 审核/处置错误码 → 明确文案；80008 单独提示状态冲突 */
export function describeModerationError(error) {
  const code = error?.code
  if (code === 80008) {
    return '该内容已被其他管理员处理，状态已变化；请刷新列表后重试'
  }
  if (code === 80001) return '帖子不存在或已被删除'
  if (code === 80002) return '评论不存在或已被删除'
  if (code === 20008) return '无权处置其他学校的内容'
  if (code === 20006) return '账号已被禁用，无法继续操作'
  if (code === 20001 || code === 40101) return '登录状态已失效，请重新登录'
  if (code === 10001) return error?.message || '处置理由不符合要求（1–200 字）'
  if (code === 403) return '没有权限执行该操作'
  return error?.message || '操作失败，请稍后重试'
}
