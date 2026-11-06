/**
 * 画像子资源的 mock 存储（DEV ONLY）
 * -------------------------------------------------
 * 教育经历 / 项目经历 / 技能的真实接口已就绪，这里只负责让 mock 模式
 * 也能演示完整的「录入 → 生成简历」链路，字段与 backend/docs/api/01 §3.5–3.13 对齐。
 * 仅内存态：刷新页面即恢复初始样本，不落盘。
 */

let seq = 0
/** 稳定 id：避免刷新页面后与幂等/列表 key 冲突 */
const nextId = (prefix) => `${prefix}-${Date.now().toString(36)}-${++seq}`

let educations = [
  {
    id: 'mock-edu-1',
    school: '上海财经大学',
    major: '经济统计学',
    degree: 'BACHELOR',
    start_date: '2023-09-01',
    end_date: null,
    is_current: true,
    gpa: 3.7,
    description: '主修统计学、计量经济学与数据库；参与校内数据分析竞赛。',
    created_at: '2026-10-01T00:00:00Z',
    updated_at: '2026-10-01T00:00:00Z',
  },
]

let projects = [
  {
    id: 'mock-project-1',
    name: '校园二手交易平台',
    role: '后端开发',
    start_date: '2025-03-01',
    end_date: '2025-06-30',
    description: '面向校内学生的二手物品交易平台，负责接口设计与数据库建模。',
    tech_stack: ['FastAPI', 'MySQL', 'Redis'],
    highlights: ['接口 P95 响应 120ms', '支撑校园内 2000 并发浏览'],
    link: null,
    created_at: '2026-10-01T00:00:00Z',
    updated_at: '2026-10-01T00:00:00Z',
  },
]

let skills = [
  { name: 'Python', level: 'ADVANCED' },
  { name: 'SQL', level: 'INTERMEDIATE' },
  { name: 'FastAPI', level: 'INTERMEDIATE' },
]

/** 供 `/users/me` 组装技能字段（与真实接口 `skills[]` 同形） */
export function mockSkills() {
  return skills.map((item) => ({ ...item }))
}

function fail(code, message) {
  return { code, message, data: null }
}

function cleanText(value) {
  return String(value ?? '').trim()
}

function dateOrderInvalid(start, end) {
  return Boolean(start && end && end < start)
}

/* ---------------------------- 教育经历 ---------------------------- */

function listEducations() {
  return {
    code: 0,
    message: 'ok',
    data: { items: educations.map((item) => ({ ...item })) },
  }
}

function createEducation(body = {}) {
  const school = cleanText(body.school)
  const major = cleanText(body.major)
  const degree = cleanText(body.degree)
  const startDate = cleanText(body.start_date)
  if (!school || !major || !degree || !startDate) {
    return fail(10001, '学校、专业、学历与开始日期为必填项')
  }
  if (dateOrderInvalid(startDate, body.end_date)) {
    return fail(10001, '结束日期不能早于开始日期')
  }
  if (!body.is_current && !body.end_date) {
    return fail(10001, '非在读经历必须填写结束日期')
  }
  if (educations.length >= 10) return fail(10003, '教育经历最多 10 条')

  const now = new Date().toISOString()
  const item = {
    id: nextId('mock-edu'),
    school,
    major,
    degree,
    start_date: startDate,
    end_date: body.is_current ? null : body.end_date || null,
    is_current: Boolean(body.is_current),
    gpa: body.gpa === '' || body.gpa === undefined ? null : Number(body.gpa),
    description: cleanText(body.description) || null,
    created_at: now,
    updated_at: now,
  }
  educations = [item, ...educations]
  return { code: 0, message: 'created', data: { education: { ...item } } }
}

function updateEducation(id, body = {}) {
  const index = educations.findIndex((item) => item.id === id)
  if (index < 0) return fail(10002, '教育经历不存在')

  const current = educations[index]
  const next = {
    ...current,
    ...Object.fromEntries(Object.entries(body).filter(([, value]) => value !== undefined)),
  }
  if (next.is_current) next.end_date = null
  if (dateOrderInvalid(next.start_date, next.end_date)) {
    return fail(10001, '结束日期不能早于开始日期')
  }
  if (!next.is_current && !next.end_date) {
    return fail(10001, '非在读经历必须填写结束日期')
  }
  next.updated_at = new Date().toISOString()
  educations[index] = next
  return { code: 0, message: 'ok', data: { education: { ...next } } }
}

function deleteEducation(id) {
  if (!educations.some((item) => item.id === id)) return fail(10002, '教育经历不存在')
  educations = educations.filter((item) => item.id !== id)
  return { code: 0, message: 'ok', data: null }
}

/* ---------------------------- 项目经历 ---------------------------- */

function listProjects() {
  return {
    code: 0,
    message: 'ok',
    data: { items: projects.map((item) => ({ ...item })) },
  }
}

function normalizeProject(body) {
  return {
    tech_stack: (body.tech_stack || []).map(cleanText).filter(Boolean),
    highlights: (body.highlights || []).map(cleanText).filter(Boolean),
  }
}

function createProject(body = {}) {
  const name = cleanText(body.name)
  const role = cleanText(body.role)
  const startDate = cleanText(body.start_date)
  if (!name || !role || !startDate) return fail(10001, '项目名称、角色与开始日期为必填项')
  if (dateOrderInvalid(startDate, body.end_date)) {
    return fail(10001, '结束日期不能早于开始日期')
  }
  if (projects.length >= 20) return fail(10003, '项目经验最多 20 条')

  const now = new Date().toISOString()
  const item = {
    id: nextId('mock-project'),
    name,
    role,
    start_date: startDate,
    end_date: body.end_date || null,
    description: cleanText(body.description) || null,
    ...normalizeProject(body),
    link: cleanText(body.link) || null,
    created_at: now,
    updated_at: now,
  }
  projects = [item, ...projects]
  return { code: 0, message: 'created', data: { project: { ...item } } }
}

function updateProject(id, body = {}) {
  const index = projects.findIndex((item) => item.id === id)
  if (index < 0) return fail(10002, '项目经验不存在')

  const current = projects[index]
  const next = {
    ...current,
    ...Object.fromEntries(Object.entries(body).filter(([, value]) => value !== undefined)),
    ...normalizeProject({ ...current, ...body }),
  }
  if (dateOrderInvalid(next.start_date, next.end_date)) {
    return fail(10001, '结束日期不能早于开始日期')
  }
  next.updated_at = new Date().toISOString()
  projects[index] = next
  return { code: 0, message: 'ok', data: { project: { ...next } } }
}

function deleteProject(id) {
  if (!projects.some((item) => item.id === id)) return fail(10002, '项目经验不存在')
  projects = projects.filter((item) => item.id !== id)
  return { code: 0, message: 'ok', data: null }
}

/* ---------------------------- 技能（覆盖式） ---------------------------- */

function replaceSkills(body = {}) {
  const list = Array.isArray(body.skills) ? body.skills : []
  if (list.length > 50) return fail(10001, '技能最多 50 项')

  const names = new Set()
  for (const item of list) {
    const name = cleanText(item?.name)
    if (!name) return fail(10001, '技能名称不能为空')
    if (names.has(name)) return fail(10001, '技能名称重复')
    if (!['BEGINNER', 'INTERMEDIATE', 'ADVANCED'].includes(item?.level)) {
      return fail(10001, '技能等级不合法')
    }
    names.add(name)
  }

  skills = list.map((item) => ({ name: cleanText(item.name), level: item.level }))
  return { code: 0, message: 'ok', data: { skills: mockSkills() } }
}

/* ---------------------------- 路由分发 ---------------------------- */

const EDUCATION_ROUTE = /^\/api\/v1\/users\/me\/educations(?:\/([^/]+))?$/
const PROJECT_ROUTE = /^\/api\/v1\/users\/me\/projects(?:\/([^/]+))?$/

/**
 * 命中画像子资源时返回统一信封，未命中返回 null 交给 index.js 继续分发。
 */
export function handleProfileStoreRoute(path, method, body) {
  if (path === '/api/v1/users/me/skills') {
    if (method !== 'PUT') return null
    return replaceSkills(body)
  }

  const educationMatch = EDUCATION_ROUTE.exec(path)
  if (educationMatch) {
    const id = educationMatch[1]
    if (!id && method === 'GET') return listEducations()
    if (!id && method === 'POST') return createEducation(body)
    if (id && method === 'PATCH') return updateEducation(id, body)
    if (id && method === 'DELETE') return deleteEducation(id)
    return null
  }

  const projectMatch = PROJECT_ROUTE.exec(path)
  if (projectMatch) {
    const id = projectMatch[1]
    if (!id && method === 'GET') return listProjects()
    if (!id && method === 'POST') return createProject(body)
    if (id && method === 'PATCH') return updateProject(id, body)
    if (id && method === 'DELETE') return deleteProject(id)
    return null
  }

  return null
}
