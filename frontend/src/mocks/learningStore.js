/**
 * 学习资源内存库（DEV ONLY）
 * -------------------------------------------------
 * - 用户端只返回 PUBLISHED 且分类属于六个方向（两求职 + 四公共课）的资源；
 * - 管理员端可看到草稿/已发布/已归档；
 * - 下架（ARCHIVED）后用户端立即不可见；
 * - 数据种来自 backend/data/learning 的真实 markdown。
 */
import studyFixture from './fixtures/study-plan.json'
import {
  buildSeedResources,
  learningIndex,
  parseFrontMatter,
  resolveCategory,
  stripFrontMatter,
} from './learningDocs'

const ALLOWED_CATEGORIES = new Set([
  '计算机类',
  '金融/财会类',
  '英语语法',
  '高等数学',
  '线性代数',
  '概率论与数理统计',
])
const STORAGE_STATUS = new Set(['DRAFT', 'PUBLISHED', 'ARCHIVED'])
const LEVELS = new Set(['BEGINNER', 'INTERMEDIATE', 'ADVANCED'])

/** mock 下记录已提交的资料方向，模拟后端去重 */
const submittedRequests = new Set()

function normalizeLevel(value) {
  const level = String(value || '').toUpperCase()
  return LEVELS.has(level) ? level : ''
}

let resources = null

function ensureStore() {
  if (!resources) resources = buildSeedResources()
  return resources
}

function pageParams(url) {
  const page = Math.max(Number(url.searchParams.get('page')) || 1, 1)
  const pageSize = Math.min(
    Math.max(Number(url.searchParams.get('page_size') || url.searchParams.get('pageSize')) || 6, 1),
    50,
  )
  return { page, pageSize }
}

function collectTags(list) {
  const counts = new Map()
  list.forEach((item) => {
    (item.tags || []).forEach((tag) => counts.set(tag, (counts.get(tag) || 0) + 1))
  })
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([value]) => ({ value, label: value }))
}

function toSummary(resource) {
  const { body_markdown: _body, ...summary } = resource
  return summary
}

function filterList(url, { admin = false } = {}) {
  ensureStore()
  const category = resolveCategory(url.searchParams.get('category') || '')
  const tag = url.searchParams.get('tag') || ''
  const keyword = (url.searchParams.get('q') || url.searchParams.get('keyword') || '').trim().toLowerCase()
  const status = url.searchParams.get('status') || ''

  return resources
    .filter((item) => ALLOWED_CATEGORIES.has(item.category))
    .filter((item) => (admin ? true : item.status === 'PUBLISHED'))
    .filter((item) => (admin && status ? item.status === status : true))
    .filter((item) => (category ? item.category === category : true))
    .filter((item) => (tag ? item.tags.includes(tag) : true))
    .filter((item) => {
      if (!keyword) return true
      return [item.title, item.summary, item.audience, ...(item.tags || [])]
        .join(' ')
        .toLowerCase()
        .includes(keyword)
    })
    .sort((a, b) => {
      if (admin) {
        // 管理端优先展示最近创建/修改的资源，避免新建草稿因权重为 0 沉到末页
        const aTime = Date.parse(a.updated_at || '') || 0
        const bTime = Date.parse(b.updated_at || '') || 0
        if (aTime !== bTime) return bTime - aTime
      }
      return b.sort_weight - a.sort_weight || a.title.localeCompare(b.title, 'zh-CN')
    })
}

function listResponse(url, options) {
  const list = filterList(url, options)
  const { page, pageSize } = pageParams(url)
  const start = (page - 1) * pageSize
  return {
    code: 0,
    message: 'ok',
    data: {
      items: list.slice(start, start + pageSize).map(toSummary),
      page,
      page_size: pageSize,
      total: list.length,
      has_next: start + pageSize < list.length,
      tag_options: collectTags(list),
    },
  }
}

/** 推荐：按计划标题/目标中的标签命中打分，无命中返回空列表 */
function recommendationResponse(url) {
  const planId = url.searchParams.get('plan_id') || ''
  const plan = studyFixture.plans.find((item) => item.id === planId)
  if (!plan) {
    return { code: 0, message: 'ok', data: { items: [], total: 0, page: 1, page_size: 3, has_next: false } }
  }

  const text = `${plan.title} ${plan.goal}`.toLowerCase()
  const scored = ensureStore()
    .filter((item) => item.status === 'PUBLISHED' && ALLOWED_CATEGORIES.has(item.category))
    .map((item) => {
      const hits = (item.tags || []).filter((tag) => text.includes(tag.toLowerCase()))
      return {
        resource: item,
        score: hits.length,
        reason: hits.length ? `与你计划中的「${hits[0]}」相关` : '',
        matched_skills: hits,
      }
    })
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score || b.resource.sort_weight - a.resource.sort_weight)
    .slice(0, 3)
    .map((item) => ({
      ...toSummary(item.resource),
      matched_skills: item.matched_skills,
      match_reason: item.reason,
    }))

  return {
    code: 0,
    message: 'ok',
    data: { items: scored, total: scored.length, page: 1, page_size: 3, has_next: false },
  }
}

function findResource(id) {
  return ensureStore().find((item) => item.id === id) || null
}

/** 学习资源需求反馈：模拟后端校验与去重 */
function resourceRequestResponse(body = {}) {
  const target = String(body?.target_job_title || '').trim()
  if (!target) {
    return { code: 10004, message: '请填写目标岗位方向', data: null }
  }
  const key = target.toLowerCase()
  if (submittedRequests.has(key)) {
    return { code: 11002, message: '该方向已提交过需求，我们正在补充', data: null }
  }
  submittedRequests.add(key)
  return {
    code: 0,
    message: 'ok',
    data: {
      id: `req-${Date.now().toString(36)}`,
      status: 'PENDING',
      target_job_title: target,
    },
  }
}

function decodeTitle(url) {
  const segment = url.pathname.split('/').filter(Boolean).pop() || ''
  const decoded = decodeURIComponent(segment)
    .replace(/\.(html?|md)$/i, '')
    .replace(/[-_]+/g, ' ')
    .trim()
  return decoded || `外部文档 · ${url.hostname}`
}

function importUrlResponse(body) {
  const rawUrl = String(body?.url || '').trim()
  let parsed
  try {
    parsed = new URL(rawUrl)
  } catch {
    return { code: 70014, message: '地址不合法，请粘贴完整的 http(s) 链接', data: null }
  }
  if (!/^https?:$/.test(parsed.protocol)) {
    return { code: 70014, message: '地址不合法，仅支持 http(s) 链接', data: null }
  }
  if (/blocked/i.test(parsed.hostname)) {
    return { code: 70015, message: '目标站点拒绝抓取（robots.txt 不允许）', data: null }
  }
  if (/slow|timeout/i.test(parsed.hostname)) {
    return { code: 70016, message: '抓取超时，目标站点未在限定时间内响应', data: null }
  }
  if (/large|huge/i.test(parsed.pathname)) {
    return { code: 70017, message: '页面内容过大，超过导入大小限制', data: null }
  }
  if (/\.pdf$/i.test(parsed.pathname)) {
    return { code: 70018, message: '不是可识别的文本内容（PDF 暂不支持）', data: null }
  }

  const finance = /finance|bank|account|stock|bond|valuation|财报|金融|会计|债券|估值/i.test(rawUrl)
  const title = decodeTitle(parsed)
  const resource = {
    id: `res-external-${Date.now()}`,
    title,
    category: finance ? '金融/财会类' : '计算机类',
    summary: `从 ${parsed.hostname} 导入的外部学习资料`,
    tags: ['外部导入'],
    audience: '',
    level: 'BEGINNER',
    estimated_minutes: 20,
    prerequisites: [],
    body_markdown: [
      `# ${title}`,
      '',
      `> 来源：${parsed.href}`,
      '',
      '该资源由「从链接导入」抓取并保存，以下为演示正文。',
      '',
      '## 核心要点',
      '',
      '- 外部链接导入后会标记来源域名，便于回溯原文。',
      '- 正文为纯文本 markdown，阅读时会先转义再渲染。',
      '',
      `原文链接：[${parsed.hostname}](${parsed.href})`,
    ].join('\n'),
    source_type: 'URL_IMPORT',
    source_url: parsed.href,
    source_domain: parsed.hostname,
    status: 'DRAFT',
    sort_weight: 5,
  }
  ensureStore().unshift(resource)
  return {
    code: 0,
    message: 'imported',
    data: { resource, title, source_domain: parsed.hostname, import_status: 'IMPORTED' },
  }
}

function createResourceResponse(body, { status = 'DRAFT' } = {}) {
  const title = String(body?.title || '').trim()
  const category = resolveCategory(body?.category)
  if (!title) return { code: 70012, message: '标题不能为空', data: null }
  if (!ALLOWED_CATEGORIES.has(category)) {
    return { code: 70012, message: '分类不在允许范围内（计算机类、金融/财会类、英语语法、高等数学、线性代数、概率论与数理统计）', data: null }
  }
  const bodyMarkdown = String(body?.body_markdown ?? body?.body ?? '')
  if (!bodyMarkdown.trim()) return { code: 70012, message: '正文不能为空', data: null }

  const audience = Array.isArray(body?.audience) ? body.audience.join('、') : String(body?.audience || '')
  const resource = {
    id: `res-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    title,
    category,
    summary: String(body?.summary || ''),
    tags: Array.isArray(body?.tags) ? body.tags : [],
    audience,
    level: normalizeLevel(body?.level || body?.difficulty) || 'BEGINNER',
    estimated_minutes: Number(body?.estimated_minutes) || 0,
    prerequisites: [],
    body_markdown: bodyMarkdown,
    source_type: 'SELF',
    source_url: '',
    source_domain: '',
    status,
    sort_weight: Number(body?.sort_weight) || 0,
    updated_at: new Date().toISOString(),
    updated_by_name: '演示管理员',
  }
  ensureStore().unshift(resource)
  return { code: 0, message: 'created', data: { resource } }
}

function updateResourceResponse(id, body) {
  const resource = findResource(id)
  if (!resource) return { code: 70011, message: '资源不存在或已被删除', data: null }

  const category =
    body?.category === undefined ? resource.category : resolveCategory(body.category)
  if (!ALLOWED_CATEGORIES.has(category)) {
    return { code: 70012, message: '分类不在允许范围内（计算机类、金融/财会类、英语语法、高等数学、线性代数、概率论与数理统计）', data: null }
  }
  if (typeof body?.title === 'string' && !body.title.trim()) {
    return { code: 70012, message: '标题不能为空', data: null }
  }
  const nextStatus =
    body?.status === undefined ? resource.status : String(body.status).toUpperCase()
  if (!STORAGE_STATUS.has(nextStatus)) {
    return { code: 70012, message: '资源状态不合法', data: null }
  }
  if (body?.sort_weight !== undefined && !Number.isFinite(Number(body.sort_weight))) {
    return { code: 70012, message: '排序权重必须是数字', data: null }
  }

  const patch = {
    title: body?.title ?? resource.title,
    category,
    summary: body?.summary ?? resource.summary,
    tags: Array.isArray(body?.tags) ? body.tags : resource.tags,
    audience: Array.isArray(body?.audience)
      ? body.audience.join('、')
      : (body?.audience ?? resource.audience),
    level: normalizeLevel(body?.level || body?.difficulty || resource.level) || resource.level,
    estimated_minutes: Number(body?.estimated_minutes ?? resource.estimated_minutes) || 0,
    body_markdown: String(body?.body_markdown ?? resource.body_markdown),
    sort_weight: Number(body?.sort_weight ?? resource.sort_weight) || 0,
    status: nextStatus,
    updated_at: new Date().toISOString(),
    updated_by_name: '演示管理员',
  }
  Object.assign(resource, patch)
  return { code: 0, message: 'ok', data: { resource } }
}

function importDocumentsResponse(body) {
  const documents = Array.isArray(body?.documents) ? body.documents : []
  if (!documents.length) return { code: 70012, message: '没有可导入的 md 文件', data: null }

  let imported = 0
  const errors = []
  documents.forEach((doc) => {
    const filename = String(doc?.filename || '未命名.md')
    const content = String(doc?.content || '')
    if (!content.trim()) {
      errors.push({ filename, message: '文件内容为空' })
      return
    }
    // 种子 md 没有 front matter，用 backend/data/learning/index.json 按文件名补齐元数据
    const fileMeta = parseFrontMatter(content)
    const seedMeta = learningIndex.resources.find((item) => item.file === filename) || {}
    const meta = { ...seedMeta, ...fileMeta }
    const category = resolveCategory(meta.category)
    if (!ALLOWED_CATEGORIES.has(category)) {
      errors.push({ filename, message: '缺少合法分类（front matter 或 index.json 均为空）' })
      return
    }
    const title = String(meta.title || filename.replace(/\.md$/i, '')).trim()
    const resource = {
      id: String(meta.id || `md-${Date.now()}-${imported}`),
      title,
      category,
      summary: String(meta.summary || ''),
      tags: Array.isArray(meta.tags) ? meta.tags : [],
      audience: Array.isArray(meta.audience) ? meta.audience.join('、') : String(meta.audience || ''),
      level: String(meta.level || meta.difficulty || 'BEGINNER').toUpperCase(),
      estimated_minutes: Number(meta.minutes ?? meta.estimated_minutes) || 0,
      prerequisites: [],
      body_markdown: stripFrontMatter(content),
      source_type: 'SELF',
      source_url: '',
      source_domain: '',
      status: 'DRAFT',
      sort_weight: Number(meta.sort_weight) || 0,
      updated_at: new Date().toISOString(),
      updated_by_name: '演示管理员',
    }
    // 与后端一致：按资源 id 幂等 upsert，已存在则整篇更新
    const store = ensureStore()
    const existing = store.find((item) => item.id === resource.id)
    if (existing) {
      Object.assign(existing, resource)
    } else {
      store.unshift(resource)
    }
    imported += 1
  })
  return {
    code: 0,
    message: 'ok',
    data: { imported, failed: errors.length, errors },
  }
}

/**
 * 统一入口：返回 null 表示不是资源路由，交给 mocks/index.js 继续匹配。
 */
export function handleLearningStoreRoute(path, method, body, url, empty = false) {
  const isLearning = path.startsWith('/api/v1/learning/resources')
  const isAdmin = path.startsWith('/api/v1/learning/admin/resources')
  const isReferenceImport = path === '/api/v1/learning/references'
  const isResourceRequest = path === '/api/v1/learning/resource-requests'
  if (!isLearning && !isAdmin && !isReferenceImport && !isResourceRequest) return null

  if (empty) {
    if (method === 'GET') {
      return {
        code: 0,
        message: 'ok',
        data: {
          items: [],
          total: 0,
          page: 1,
          page_size: 6,
          has_next: false,
          tag_options: [],
        },
      }
    }
    return { code: 0, message: 'ok', data: null }
  }

  // 用户端
  if (path === '/api/v1/learning/resources' && method === 'GET') {
    return listResponse(url)
  }
  if (path === '/api/v1/learning/recommendations' && method === 'GET') {
    return recommendationResponse(url)
  }
  if (isReferenceImport && method === 'POST') {
    return importUrlResponse(body)
  }
  if (isResourceRequest && method === 'POST') {
    return resourceRequestResponse(body)
  }
  if (isLearning && method === 'GET') {
    const id = path.split('/').filter(Boolean).pop()
    const resource = findResource(id)
    if (!resource || resource.status !== 'PUBLISHED') {
      return { code: 70011, message: '资源不存在或未发布', data: null }
    }
    return { code: 0, message: 'ok', data: { resource } }
  }

  // 管理员端
  if (path === '/api/v1/learning/admin/resources' && method === 'GET') {
    return listResponse(url, { admin: true })
  }
  if (path === '/api/v1/learning/admin/resources' && method === 'POST') {
    return createResourceResponse(body)
  }
  if (path === '/api/v1/learning/admin/resources/import' && method === 'POST') {
    return importDocumentsResponse(body)
  }
  if (path.startsWith('/api/v1/learning/admin/resources/') && method === 'GET') {
    const id = path.split('/').filter(Boolean).pop()
    const resource = findResource(id)
    if (!resource) return { code: 70011, message: '资源不存在或已被删除', data: null }
    return { code: 0, message: 'ok', data: { resource } }
  }

  const segments = path.split('/').filter(Boolean)
  const resourceIndex = segments.indexOf('resources') + 1
  if (resourceIndex > 0 && segments[resourceIndex]) {
    const id = segments[resourceIndex]
    const action = segments[resourceIndex + 1]
    if (method === 'PATCH' && !action) return updateResourceResponse(id, body)
  }

  return { code: 40401, message: `Mock 接口未实现：${path}`, data: null }
}
