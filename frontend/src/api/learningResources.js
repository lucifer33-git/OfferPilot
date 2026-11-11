/**
 * 学习资源接口适配层
 * -------------------------------------------------
 * 契约来源：backend/docs/api/32-learning.md（v0.3.7）。
 * 所有路径与字段映射集中在本文件，页面组件不感知后端字段名。
 *
 * - GET  /learning/resources                        列表（page/page_size/category/tag/q）
 * - GET  /learning/resources/{id}                   详情（含 body_markdown，仅 PUBLISHED）
 * - GET  /learning/recommendations                  计划推荐（plan_id）
 * - POST /learning/references                       从 URL 导入（管理员，DRAFT）
 * - GET  /learning/admin/resources                  管理员列表
 * - GET  /learning/admin/resources/{id}             管理员详情（含草稿正文）
 * - POST /learning/admin/resources                  新建
 * - PATCH /learning/admin/resources/{id}            编辑 / 状态 / 权重
 * - POST /learning/admin/resources/import           批量导入 md（multipart）
 */
import { ApiError, request } from './client'

/** 页面与筛选器只允许这六个分类（两个求职方向 + 四个公共课方向） */
export const RESOURCE_CATEGORIES = Object.freeze([
  { value: '计算机类', label: '计算机类' },
  { value: '金融/财会类', label: '金融/财会类' },
  { value: '英语语法', label: '英语语法' },
  { value: '高等数学', label: '高等数学' },
  { value: '线性代数', label: '线性代数' },
  { value: '概率论与数理统计', label: '概率论与数理统计' },
])

const ALLOWED_CATEGORIES = new Set(RESOURCE_CATEGORIES.map((item) => item.value))

/** 后端种子/接口可能用枚举，页面统一展示中文类目 */
const CATEGORY_ALIASES = {
  COMPUTER: '计算机类',
  COMPUTER_SCIENCE: '计算机类',
  FINANCE_ACCOUNTING: '金融/财会类',
  FINANCE: '金融/财会类',
  ACCOUNTING: '金融/财会类',
  ENGLISH_GRAMMAR: '英语语法',
  MATH_CALCULUS: '高等数学',
  MATH_LINEAR_ALGEBRA: '线性代数',
  MATH_PROB_STATS: '概率论与数理统计',
}

function normalizeCategory(value) {
  const raw = String(value || '').trim()
  if (!raw) return ''
  return CATEGORY_ALIASES[raw.toUpperCase()] || raw
}

/** 页面用中文类目，提交给后端时统一转成枚举 */
const CATEGORY_ENUM = {
  '计算机类': 'COMPUTER',
  '金融/财会类': 'FINANCE_ACCOUNTING',
  '英语语法': 'ENGLISH_GRAMMAR',
  '高等数学': 'MATH_CALCULUS',
  '线性代数': 'MATH_LINEAR_ALGEBRA',
  '概率论与数理统计': 'MATH_PROB_STATS',
}

function toCategoryEnum(value) {
  const raw = String(value || '').trim()
  if (!raw) return ''
  const upper = raw.toUpperCase()
  if (upper === 'COMPUTER' || upper === 'COMPUTER_SCIENCE') return 'COMPUTER'
  if (upper === 'FINANCE_ACCOUNTING' || upper === 'FINANCE' || upper === 'ACCOUNTING') {
    return 'FINANCE_ACCOUNTING'
  }
  if (upper === 'ENGLISH_GRAMMAR') return 'ENGLISH_GRAMMAR'
  if (upper === 'MATH_CALCULUS') return 'MATH_CALCULUS'
  if (upper === 'MATH_LINEAR_ALGEBRA') return 'MATH_LINEAR_ALGEBRA'
  if (upper === 'MATH_PROB_STATS') return 'MATH_PROB_STATS'
  return CATEGORY_ENUM[raw] || ''
}

export const RESOURCE_STATUS = Object.freeze({
  DRAFT: '草稿',
  PUBLISHED: '已发布',
  ARCHIVED: '已归档',
})

export const RESOURCE_STATUS_OPTIONS = Object.freeze([
  { value: 'DRAFT', label: '草稿' },
  { value: 'PUBLISHED', label: '已发布' },
  { value: 'ARCHIVED', label: '已归档' },
])

export const RESOURCE_LEVEL = Object.freeze({
  BEGINNER: '入门',
  INTERMEDIATE: '进阶',
  ADVANCED: '高级',
})

export const RESOURCE_LEVEL_OPTIONS = Object.freeze([
  { value: 'BEGINNER', label: '入门' },
  { value: 'INTERMEDIATE', label: '进阶' },
  { value: 'ADVANCED', label: '高级' },
])

export const RESOURCE_SOURCE = Object.freeze({
  SELF: '站内文档',
  EXTERNAL: '来自外部链接',
})

export function isAllowedCategory(category) {
  return ALLOWED_CATEGORIES.has(String(category || '').trim())
}

/* ---------------- 角色判断（统一收敛到 constants/roles.js） ---------------- */

/**
 * 兼容旧导入：角色解析与三档权限都在 `constants/roles.js`。
 * 新代码请直接使用 `useAdminAccess` / `canAccessRole`，不要在这里加角色逻辑。
 */
export { getUserRole, isAdminUser } from '@/constants/roles'

/* ---------------- 归一化 ---------------- */

function asNumber(value, fallback = 0) {
  const number = Number(value)
  return Number.isFinite(number) ? number : fallback
}

function asArray(value) {
  return Array.isArray(value) ? value : []
}

function normalizeTags(value) {
  if (Array.isArray(value)) {
    return value
      .map((tag) => (typeof tag === 'string' ? tag : tag?.name || tag?.label || ''))
      .map((tag) => tag.trim())
      .filter(Boolean)
  }
  if (typeof value === 'string') {
    return value
      .split(/[,，、]/)
      .map((tag) => tag.trim())
      .filter(Boolean)
  }
  return []
}

function resolveSourceType(raw) {
  const type = String(raw?.source_type || raw?.sourceType || raw?.source || '').toUpperCase()
  if (type === 'EXTERNAL') return 'EXTERNAL'
  if (type === 'SELF') return 'SELF'
  return raw?.source_url || raw?.sourceUrl ? 'EXTERNAL' : 'SELF'
}

function domainFromUrl(url) {
  if (!url) return ''
  try {
    return new URL(url).hostname
  } catch {
    return ''
  }
}

function normalizeLevel(level) {
  const value = String(level || '').toUpperCase()
  return RESOURCE_LEVEL[value] ? value : ''
}

export function normalizeResource(raw) {
  if (!raw || typeof raw !== 'object') return null
  const category = normalizeCategory(raw.category || raw.category_name)
  // 不在白名单内的分类不进入页面，避免脏数据把页面筛选器撑散
  if (!isAllowedCategory(category)) return null

  const id = raw.id ?? raw.resource_id ?? raw.resourceId
  if (id === undefined || id === null) return null

  const sourceType = resolveSourceType(raw)
  const sourceUrl = raw.source_url || raw.sourceUrl || ''
  const bodyMarkdown =
    raw.body_markdown ?? raw.content_markdown ?? raw.markdown ?? raw.body ?? raw.content ?? ''
  const status = String(raw.status || '').toUpperCase()

  return {
    id: String(id),
    title: String(raw.title || raw.name || '未命名资源'),
    category,
    summary: String(raw.summary || raw.description || ''),
    tags: normalizeTags(raw.tags),
    audience: Array.isArray(raw.audience)
      ? raw.audience.filter(Boolean).join('、')
      : String(raw.audience || raw.target_audience || ''),
    level: normalizeLevel(raw.level || raw.difficulty),
    levelLabel: RESOURCE_LEVEL[normalizeLevel(raw.level || raw.difficulty)] || '',
    durationMinutes: asNumber(raw.estimated_minutes ?? raw.duration_minutes ?? raw.minutes, 0),
    bodyMarkdown: String(bodyMarkdown || ''),
    sourceType,
    sourceUrl: String(sourceUrl || ''),
    sourceDomain: String(raw.source_domain || raw.sourceDomain || domainFromUrl(sourceUrl)),
    isExternal: sourceType === 'EXTERNAL',
    status,
    statusLabel: RESOURCE_STATUS[status] || status,
    sortWeight: asNumber(raw.sort_weight ?? raw.weight),
    updatedAt: raw.updated_at || raw.updatedAt || '',
    updatedBy: raw.updated_by_name || raw.updated_by || raw.updatedBy || '',
    matchReason: String(raw.match_reason || raw.matchReason || raw.reason || ''),
  }
}

function collectTagOptions(items) {
  const counts = new Map()
  items.forEach((item) => {
    item.tags.forEach((tag) => counts.set(tag, (counts.get(tag) || 0) + 1))
  })
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([value]) => ({ value, label: value }))
}

function normalizeListPayload(payload, fallbackPage = 1, fallbackPageSize = 6) {
  const root = payload && typeof payload === 'object' ? payload : {}
  const rawItems = Array.isArray(root)
    ? root
    : asArray(root.items ?? root.list ?? root.resources ?? root.results)
  const items = rawItems.map(normalizeResource).filter(Boolean)
  const tagOptions = asArray(root.tag_options ?? root.tagOptions ?? root.tags)
    .map((tag) => (typeof tag === 'string' ? { value: tag, label: tag } : tag))
    .filter((tag) => tag?.value)
  return {
    items,
    page: asNumber(root.page, fallbackPage),
    pageSize: asNumber(root.page_size ?? root.pageSize, fallbackPageSize),
    total: asNumber(root.total, items.length),
    hasNext: Boolean(root.has_next ?? root.hasNext),
    tagOptions: tagOptions.length ? tagOptions : collectTagOptions(items),
  }
}

/** 后端推荐返回 { items: [{ resource, matched_skills, score }] } */
export function normalizeRecommendationList(payload) {
  const root = payload && typeof payload === 'object' ? payload : {}
  const rawItems = Array.isArray(root) ? root : asArray(root.items ?? root.resources ?? root.results)
  const items = rawItems
    .map((entry) => {
      const resource = normalizeResource(entry?.resource ?? entry)
      if (!resource) return null
      const matched = asArray(entry?.matched_skills)
      return {
        ...resource,
        // 命中技能用于在资源卡片上说明「为什么推荐这篇」
        matchedSkills: matched,
        matchReason: matched.length ? `与计划技能「${matched.join('、')}」相关` : resource.matchReason,
      }
    })
    .filter(Boolean)
  return { items, total: items.length, page: 1, pageSize: items.length, hasNext: false }
}

/* ---------------- 用户端接口 ---------------- */

export async function listResources({
  page = 1,
  pageSize = 6,
  category = '',
  tag = '',
  keyword = '',
} = {}) {
  const data = await request('/learning/resources', {
    params: {
      page,
      page_size: pageSize,
      category: toCategoryEnum(category),
      tag,
      q: keyword,
    },
  })
  return normalizeListPayload(data, page, pageSize)
}

export async function getResourceDetail(id) {
  const data = await request(`/learning/resources/${encodeURIComponent(id)}`)
  const raw = data?.resource ?? data?.detail ?? data
  const resource = normalizeResource(raw)
  if (!resource) throw new ApiError('资源不存在或未发布', 70011)
  return resource
}

export async function getPlanRecommendations(planId) {
  const data = await request('/learning/recommendations', {
    params: { plan_id: planId },
  })
  return normalizeRecommendationList(data)
}

/* ---------------- URL 导入（管理员专属，入口按 role 隐藏，接口失败再兜底提示） ---------------- */

export async function importResourceFromUrl(url) {
  const data = await request('/learning/references', {
    method: 'POST',
    body: { url },
  })
  const raw = data?.resource ?? data?.import ?? data
  const resource = normalizeResource(raw)
  if (!resource) throw new ApiError('导入成功，但返回的资源信息不完整', 5001)
  return resource
}

const IMPORT_ERROR_RULES = [
  {
    // 管理端鉴权失败（HTTP 403 / 业务码 20008）必须先于「来源站点拒绝抓取」判断
    kind: 'admin_required',
    title: '需要管理员权限',
    hint: '「从链接导入」仅管理员可用，如需使用请联系管理员。',
    codes: [403, 20008],
    pattern: /仅管理员|权限不足|admin required/i,
  },
  {
    kind: 'fetch_failed',
    title: '抓取失败',
    hint: '目标站点暂时无法访问，请稍后重试或更换链接',
    codes: [502, 70019],
    pattern: /抓取失败|网络|502/i,
  },
  {
    kind: 'invalid_url',
    title: '地址不合法',
    hint: '请粘贴完整的 http(s) 链接，例如 https://example.com/article',
    codes: [70014],
    pattern: /地址|链接|url|格式不合法|invalid url/i,
  },
  {
    kind: 'blocked',
    title: '目标站点拒绝抓取',
    hint: '该站点不允许自动抓取，可改用「新建资源」粘贴正文',
    codes: [70015],
    pattern: /拒绝|禁止抓取|robots|forbidden|blocked/i,
  },
  {
    kind: 'timeout',
    title: '抓取超时',
    hint: '目标页面响应过慢，请稍后重试或更换链接',
    codes: [504, 70016],
    pattern: /超时|timeout|timed out/i,
  },
  {
    kind: 'too_large',
    title: '内容过大',
    hint: '页面内容超过大小限制，请改为手动新建资源',
    codes: [413, 70017],
    pattern: /过大|超过.*(大小|限制)|too large|payload too large/i,
  },
  {
    kind: 'unsupported',
    title: '不是可识别的文本内容',
    hint: '仅支持网页正文，暂不支持 PDF、图片或登录后内容',
    codes: [415, 70018],
    pattern: /非文本|不支持.*(格式|类型)|内容类型|content type|unsupported/i,
  },
]

export function describeImportError(error) {
  const code = Number(error?.code)
  const message = String(error?.message || '')
  const rule = IMPORT_ERROR_RULES.find(
    (item) => item.codes.includes(code) || item.pattern.test(message),
  )
  if (rule) return { kind: rule.kind, title: rule.title, hint: rule.hint, message }
  return {
    kind: 'unknown',
    title: message || '导入失败',
    hint: '请稍后重试；若持续失败，可手动新建资源',
    message,
  }
}

/* ---------------- 管理员接口 ---------------- */

const ADMIN_BASE = '/learning/admin/resources'

export async function listAdminResources({
  page = 1,
  pageSize = 10,
  status = '',
  category = '',
  keyword = '',
} = {}) {
  const data = await request(ADMIN_BASE, {
    params: {
      page,
      page_size: pageSize,
      status,
      category: toCategoryEnum(category),
      q: keyword,
    },
  })
  return normalizeListPayload(data, page, pageSize)
}

function toResourcePayload(payload) {
  // 页面使用 camelCase 与中文类目；提交时统一转成后端的 enum + snake_case
  const audience = Array.isArray(payload.audience)
    ? payload.audience
    : String(payload.audience || '').split(/[,，、]/)
  return {
    title: payload.title,
    category: toCategoryEnum(payload.category),
    summary: payload.summary || '',
    tags: (payload.tags || []).slice(0, 10),
    audience: audience
      .map((item) => String(item).trim())
      .filter(Boolean)
      .slice(0, 8),
    difficulty: payload.level || 'BEGINNER',
    estimated_minutes: Math.max(1, Number(payload.durationMinutes) || 30),
    body_markdown: payload.bodyMarkdown,
    sort_weight: Number(payload.sortWeight) || 0,
  }
}

export async function getAdminResourceDetail(id) {
  const data = await request(`${ADMIN_BASE}/${encodeURIComponent(id)}`)
  const resource = normalizeResource(data?.resource ?? data)
  if (!resource) throw new ApiError('资源不存在或已被删除', 70011)
  return resource
}

export async function createResource(payload) {
  const data = await request(ADMIN_BASE, {
    method: 'POST',
    body: toResourcePayload(payload),
  })
  const resource = normalizeResource(data?.resource ?? data)
  if (!resource) throw new ApiError('保存成功，但返回的资源信息不完整', 5001)
  return resource
}

export async function updateResource(id, payload) {
  const data = await request(`${ADMIN_BASE}/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: toResourcePayload(payload),
  })
  const resource = normalizeResource(data?.resource ?? data)
  if (!resource) throw new ApiError('保存成功，但返回的资源信息不完整', 5001)
  return resource
}

export async function updateResourceStatus(id, status) {
  const data = await request(`${ADMIN_BASE}/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: { status },
  })
  return normalizeResource(data?.resource ?? data)
}

export async function updateResourceWeight(id, sortWeight) {
  const data = await request(`${ADMIN_BASE}/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    body: { sort_weight: Number(sortWeight) || 0 },
  })
  return normalizeResource(data?.resource ?? data)
}

export async function importMarkdownDocuments(documents) {
  const form = new FormData()
  documents.forEach((doc) => {
    const filename = doc.filename || 'untitled.md'
    form.append('files', new File([doc.content || ''], filename, { type: 'text/markdown' }))
  })
  const data = await request(`${ADMIN_BASE}/import`, { method: 'POST', body: form })
  const failures = asArray(data?.failures ?? data?.errors)
  return {
    imported: asNumber(data?.inserted, 0) + asNumber(data?.updated, 0),
    failed: failures.length,
    errors: failures.map((item) => ({
      filename: String(item?.file || item?.filename || ''),
      message: String(item?.reason || item?.message || '导入失败'),
    })),
  }
}

export function describeAdminError(error) {
  const code = Number(error?.code)
  if (code === 403 || code === 20008) return '无管理员权限，请联系管理员确认账号状态'
  if (code === 404 || code === 70011) return '资源不存在或已被删除'
  if (code === 409 || code === 70013) return '资源 id 已存在，请修改 id 或直接编辑已有资源'
  if (code === 422 || code === 70012 || code === 10001) {
    return error?.message || '提交内容不合法，请检查标题、分类与正文'
  }
  if (code === 413 || code === 70017) return '正文内容过大，请精简后再保存'
  return error?.message || '操作失败，请稍后重试'
}
