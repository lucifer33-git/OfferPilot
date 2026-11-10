/**
 * 轻量 fetch 拦截（DEV ONLY）
 * -------------------------------------------------
 * 不引入 MSW / Service Worker，直接替换 window.fetch：
 * - 仅拦截 /api/v1/*，其余请求透传给原生 fetch；
 * - 统一返回 { code, message, data }；
 * - 支持 ?__scenario=normal|empty|loading|error|restricted 场景模拟；
 * - 数据来自 ./fixtures/*.json 静态文件，不连接任何数据库。
 *
 * 演示账号不限额度：这里没有任何配额、次数或积分扣减逻辑，
 * entitlement 字段只是数据结构里的注释性占位。
 */
import aiConfigFixture from './fixtures/ai-config.json'
import chinaCitiesFixture from './fixtures/china-cities.json'
import dashboardFixture from './fixtures/dashboard.json'
import messagesFixture from './fixtures/messages.json'
import reportsFixture from './fixtures/job-reports.json'
import resumeFixture from './fixtures/resume.json'
import resumeTemplatesFixture from './fixtures/resume-templates.json'
import studyFixture from './fixtures/study-plan.json'
import techFrontierFixture from './fixtures/tech-frontier.json'
import userCenterFixture from './fixtures/user-center.json'
import { handleAgentCommandRoute } from './agentStore'
import { handleAssistantStoreRoute } from './assistantStore'
import {
  assignRole as mockAssignRole,
  listUsers as mockListUsers,
  revokeRole as mockRevokeRole,
} from './adminUsersStore'
import { handleCommunityStoreRoute } from './communityStore'
import {
  createFeedback as mockCreateFeedback,
  listAdmin as mockListAdminFeedback,
  listMine as mockListMineFeedback,
  updateStatus as mockUpdateFeedbackStatus,
} from './feedbackStore'
import { handleLearningStoreRoute } from './learningStore'
import { handleModerationStoreRoute } from './moderationStore'
import { handleProfileStoreRoute, mockSkills } from './profileStore'
import { getStudentIdRule } from '@/constants/schools'
import { getScenario } from './scenario'

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

/** multipart 上传（批量导入 md）：转成 { documents: [{ filename, content }] } */
async function parseFormDataBody(form) {
  const documents = []
  for (const [key, value] of form.entries()) {
    if (typeof value === 'string' || !value) continue
    documents.push({ filename: value.name || `${key}.md`, content: await value.text() })
  }
  return { documents }
}

/** 私信内存副本：发送消息会追加，便于同一页面内轮询刷新 */
const messageStore = JSON.parse(JSON.stringify(messagesFixture))
/** 记录已失败过一次的发送，保证「重试」能成功 */
const failedOnce = new Set()
/** AI 配置内存副本：保存 / 删除会立即生效（仅开发模式） */
let aiConfig = { ...aiConfigFixture }
/** AI 连接测试：按配置内容模拟三类可读失败，便于演示错误提示 */
function testAiRoute(body) {
  const baseUrl = String(body?.baseUrl || '')
  const model = String(body?.model || '')
  const apiKey = String(body?.apiKey || '')
  if (/offline|unreachable/i.test(baseUrl)) return { code: 60002, message: '网络不通', data: null }
  if (/invalid/i.test(apiKey)) return { code: 60003, message: '密钥无效', data: null }
  if (/missing|unknown/i.test(model)) return { code: 60004, message: '模型不存在', data: null }
  return {
    code: 0,
    message: 'ok',
    data: {
      models: [...new Set([model, 'deepseek-chat', 'deepseek-reasoner'])],
      latencyMs: 132,
      testedAt: '刚刚',
    },
  }
}

/** 会话摘要：列表不返回消息正文 */
function conversationList() {
  return messageStore.conversations.map(({ messages: _messages, ...summary }) => summary)
}
function sendMessageRoute(conversationId, body) {
  const conversation = messageStore.conversations.find((item) => item.id === conversationId)
  if (!conversation) return { code: 40402, message: '未找到该会话', data: null }
  const content = String(body?.content || '').trim()
  if (!content) return { code: 40001, message: '消息内容不能为空', data: null }

  // 便于验证「发送失败可重试」：内容包含 #fail 时首次失败，重试成功
  if (content.includes('#fail') && !failedOnce.has(`${conversationId}:${content}`)) {
    failedOnce.add(`${conversationId}:${content}`)
    return { code: 5002, message: '消息发送失败（mock 演示），可点击重试', data: null }
  }

  const message = {
    id: `m-sent-${Date.now()}`,
    sender: 'me',
    day: '今天',
    time: '刚刚',
    content,
  }
  conversation.messages.push(message)
  conversation.lastMessage = content
  conversation.updatedAt = '刚刚'
  return { code: 0, message: 'ok', data: message }
}

/** 学号脱敏：仅保留前后各 2 位，与后端 mask_student_id 口径一致 */
function maskStudentId(value) {
  const text = String(value || '')
  if (text.length <= 4) return text
  return `${text.slice(0, 2)}${'*'.repeat(text.length - 4)}${text.slice(-2)}`
}

/**
 * `/api/v1/users/me` 的内存副本：GET / PATCH 共用。
 * 字段对齐后端 UserDetail / ProfileUpdate，真实接口就绪后可直接切换。
 */
let usersMe = null
function getUsersMe() {
  if (usersMe) return usersMe
  const p = userCenterFixture.profile || {}
  usersMe = {
    id: 'mock-user-001',
    phone: '13800138000',
    student_id: '20******56',
    nickname: p.name || '演示用户',
    real_name: p.realName || p.name || '',
    gender: null,
    school: p.school || '上海财经大学',
    school_code: 'SUFE',
    major: '经济统计学',
    degree: p.degree || 'BACHELOR',
    graduation_year: p.graduationYear || 2027,
    city: p.city || '上海',
    target_industries: ['券商', '互联网'],
    target_job_titles: ['券商研究所', '数据分析实习生'],
    skills: mockSkills(),
    // role 决定管理入口（三档）；status 仅表示账号生命周期
    role:
      { admin: 'SUPER_ADMIN', 'school-admin': 'SCHOOL_ADMIN' }[getScenario()] || 'USER',
    status: 'ACTIVE',
    entitlement_type: 'SUFE_FREE',
    quota_remaining: userCenterFixture.quota?.remaining ?? 12,
    checked_in_today: getQuotaCheckIn().date === beijingDate(),
    profile_completeness: getScenario() === 'incomplete' ? 20 : 82,
    created_at: '2026-10-01T00:00:00Z',
    updated_at: new Date().toISOString(),
  }
  // 技能走独立的覆盖式存储，这里每次读取都同步，保证 GET /users/me 与 PUT /skills 一致
  usersMe.skills = mockSkills()
  return usersMe
}

/** PATCH 白名单：与 backend ProfileUpdate 可写字段一致 */
const PROFILE_PATCH_KEYS = [
  'nickname',
  'real_name',
  'gender',
  'school',
  'school_code',
  'major',
  'degree',
  'graduation_year',
  'city',
  'target_industries',
  'target_job_titles',
]

/* ---------------- 每日签到（mock 内存态，北京时间自然日判重） ---------------- */

const CHECK_IN_STORAGE_KEY = 'offerpilot_mock_quota_case'
const CHECK_IN_STATE_KEY = 'offerpilot_mock_check_in'
let quotaCheckIn = null
let quotaNetworkFailed = false

/** 签到状态写入 sessionStorage：刷新页面后仍保持「今日已签到」的演示效果 */
function saveQuotaCheckIn(state) {
  try {
    sessionStorage.setItem(
      CHECK_IN_STATE_KEY,
      JSON.stringify({ date: state.date, remaining: state.remaining }),
    )
  } catch {
    // 隐私模式下不可写，忽略即可
  }
}

function getQuotaCheckIn() {
  if (quotaCheckIn) return quotaCheckIn
  const quota = userCenterFixture.quota || {}
  quotaCheckIn = {
    remaining: quota.remaining ?? 20,
    cap: quota.total ?? 20,
    date: '',
  }
  try {
    const saved = JSON.parse(sessionStorage.getItem(CHECK_IN_STATE_KEY) || 'null')
    if (saved && typeof saved.date === 'string') {
      quotaCheckIn.date = saved.date
      if (Number.isInteger(saved.remaining)) quotaCheckIn.remaining = saved.remaining
    }
  } catch {
    // 解析失败按未签到处理
  }
  // 演示「额度已满」：初始就给到上限
  if (getQuotaCase() === 'full') quotaCheckIn.remaining = quotaCheckIn.cap
  return quotaCheckIn
}

/**
 * 仅用于本地演示三种特殊分支，不影响正常流程：
 * sessionStorage / URL 参数 `offerpilot_mock_quota_case` 取 full | free | unlimited | network
 */
function getQuotaCase() {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get('__quota')
    return (fromUrl || sessionStorage.getItem(CHECK_IN_STORAGE_KEY) || '').trim()
  } catch {
    return ''
  }
}

/** 北京时间自然日（mock 与后端同口径，仅用于判重） */
function beijingDate() {
  return new Date(Date.now() + 8 * 3600 * 1000).toISOString().slice(0, 10)
}

function checkInRoute() {
  const quotaCase = getQuotaCase()
  if (quotaCase === 'free') {
    return { code: 30015, message: '当前处于免费窗口，无需签到', data: null }
  }
  if (quotaCase === 'unlimited') {
    return { code: 30016, message: '该账号不限额度', data: null }
  }
  // 网络失败可重试：首次失败、再点成功，便于本地验证按钮不会卡死
  if (quotaCase === 'network' && !quotaNetworkFailed) {
    quotaNetworkFailed = true
    return { code: 5001, message: '网络异常（mock 演示），请点击重试', data: null }
  }

  const state = getQuotaCheckIn()
  const today = beijingDate()

  // 同一天重复调用：返回 already_checked_in，不重复加额度
  if (state.date === today) {
    return {
      code: 0,
      message: 'ok',
      data: {
        check_in: {
          check_in_id: `mock-check-in-${today}`,
          check_in_date: today,
          already_checked_in: true,
          granted: 0,
          quota_before: state.remaining,
          quota_remaining: state.remaining,
          quota_cap: state.cap,
          capped: state.remaining >= state.cap,
        },
      },
    }
  }

  const before = state.remaining
  const granted = Math.max(Math.min(3, state.cap - before), 0)
  state.remaining = before + granted
  state.date = today
  saveQuotaCheckIn(state)
  return {
    code: 0,
    message: 'ok',
    data: {
      check_in: {
        check_in_id: `mock-check-in-${today}`,
        check_in_date: today,
        already_checked_in: false,
        granted,
        quota_before: before,
        quota_remaining: state.remaining,
        quota_cap: state.cap,
        capped: granted === 0,
      },
    },
  }
}

/* ---------------- 简历生成任务（mock 内存态，按轮询推进） ---------------- */

let resumeTasks = null
function getResumeTasks() {
  if (!resumeTasks) resumeTasks = new Map()
  return resumeTasks
}

function createMockResumeTask(body) {
  const id = `mock-resume-${Date.now()}`
  const task = {
    task_id: id,
    status: 'QUEUED',
    title: String(body?.title || '我的简历'),
    template: String(body?.template_id || 'classic'),
    target_job_id: body?.target_job_id || null,
    error: null,
    artifacts: [],
    createdAt: new Date().toISOString(),
    polls: 0,
    failAt: String(body?.title || '').includes('#fail') ? 3 : 0,
  }
  getResumeTasks().set(id, task)
  return task
}

/** 轮询推进：1–2 次 QUEUED，3–5 次 PROCESSING，第 6 次成功（或按需失败） */
function advanceMockResumeTask(taskId) {
  const task = getResumeTasks().get(taskId)
  if (!task) return null
  task.polls += 1

  if (task.failAt && task.polls >= task.failAt) {
    task.status = 'FAILED'
    task.error = {
      code: 'MOCK_LATEX_ERROR',
      message: 'LaTeX 编译失败：中文模板缺少字体，请重试或更换模板',
      retryable: true,
    }
    task.artifacts = []
    return task
  }

  if (task.polls < 3) {
    task.status = 'QUEUED'
  } else if (task.polls < 6) {
    task.status = 'PROCESSING'
  } else {
    task.status = 'SUCCEEDED'
    task.completedAt = new Date().toISOString()
    task.artifacts = [
      {
        file_type: 'PDF',
        mime_type: 'application/pdf',
        size_bytes: 1024,
        sha256: 'mock-sha256-pdf',
        download_url: `/api/v1/resumes/${task.task_id}/files/pdf`,
      },
      {
        file_type: 'TEX',
        mime_type: 'text/x-tex',
        size_bytes: 256,
        sha256: 'mock-sha256-tex',
        download_url: `/api/v1/resumes/${task.task_id}/files/tex`,
      },
    ]
  }
  return task
}

function serializeMockTask(task) {
  return {
    task_id: task.task_id,
    status: task.status,
    title: task.title,
    template: task.template,
    target_job_id: task.target_job_id,
    error: task.error,
    created_at: task.createdAt,
    completed_at: task.completedAt || null,
    artifacts: task.artifacts,
  }
}

/** mock .tex：用真实 LaTeX 结构，便于现场验证「.tex 可下载」 */
function buildMockTex(task) {
  const text = `% OfferPilot 演示简历（mock，非真实编译产物）
\\documentclass[11pt]{article}
\\usepackage[margin=1.8cm]{geometry}
\\usepackage{fontspec}
\\setmainfont{Noto Serif CJK SC}
\\begin{document}
\\begin{center}
{\\Large \\textbf{OfferPilot Demo Resume}}\\\\
模板：${task.template}
\\end{center}
\\section*{教育背景}
上海财经大学 · 经济统计学
\\section*{实习经历}
券商研究所 · 数据分析实习生
\\end{document}
`
  return new Blob([text], { type: 'text/plain; charset=utf-8' })
}

/** mock PDF：动态计算 xref 偏移，生成可直接打开的最小 PDF（仅 ASCII） */
function buildMockPdf(task) {
  const lines = [
    'OfferPilot Demo Resume',
    `Template: ${task.template}`,
    `Task: ${task.task_id}`,
    'Generated in mock mode. Real PDF is compiled by backend LaTeX.',
  ]
  const stream = `BT /F1 12 Tf 56 780 Td 18 TL ${lines
    .map((line) => `(${line.replace(/[()\\]/g, '')}) Tj T*`)
    .join(' ')} ET`

  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
  ]

  let pdf = '%PDF-1.4\n'
  const offsets = []
  objects.forEach((object, index) => {
    offsets.push(pdf.length)
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`
  })

  const xrefStart = pdf.length
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`
  offsets.forEach((offset) => {
    pdf += `${String(offset).padStart(10, '0')} 00000 n \n`
  })
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF`

  return new Blob([pdf], { type: 'application/pdf' })
}

/**
 * 学号注册（mock）：返回与真实接口相同的 { user, tokens } 结构。
 * 便于演示错误分支：邀请码为空 → 10001；学号以 0000 结尾 → 30008（已注册/不在名单）；
 * 学号以 9999 结尾 → 30011（名额已满）；密码不合策略 → 30004；空学号由前端先拦。
 */
function registerByStudentId(body) {
  const studentId = String(body?.student_id || '').trim()
  const password = String(body?.password || '')
  if (body?.method !== 'student_id') {
    return { code: 30006, message: '当前注册方式未开放', data: null }
  }
  if (!String(body?.invite_code || '').trim()) {
    return { code: 10001, message: '本次公测必须填写邀请码', data: null, status: 422 }
  }
  const inviteCode = String(body?.invite_code || '').trim().toUpperCase()
  if (inviteCode === 'DISABLED2026') {
    return { code: 30013, message: '邀请码已停用', data: null }
  }
  if (inviteCode === 'WHUTFULL') {
    return { code: 30014, message: '本校名额已满', data: null }
  }
  const inviteEntry = INVITE_CODE_MOCK[inviteCode]
  if (!inviteEntry) {
    return { code: 30012, message: '邀请码无效', data: null }
  }
  if (inviteEntry.seats_remaining === 0) {
    return { code: 30011, message: '名额已满', data: null }
  }
  // 学校由邀请码决定，学号格式按对应学校校验
  if (!getStudentIdRule(inviteEntry.school_key).regex.test(studentId)) {
    return { code: 30007, message: '学号格式不正确', data: null }
  }
  if (studentId.endsWith('0000')) {
    return { code: 30008, message: '注册失败，请核对信息或直接登录', data: null }
  }
  // 便于本地验证「名额已满」独立提示：学号以 9999 结尾时模拟满额拒绝
  if (studentId.endsWith('9999')) {
    return { code: 30011, message: '公测名额已满', data: null, status: 409 }
  }
  if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
    return { code: 30004, message: '密码不符合安全策略', data: null }
  }
  const nickname = String(body?.nickname || '').trim() || `同学_${studentId.slice(-4)}`
  const now = new Date().toISOString()
  return {
    code: 0,
    message: 'created',
    data: {
      user: {
        id: `mock-${studentId}`,
        phone: null,
        student_id: maskStudentId(studentId),
        nickname,
        avatar_url: null,
        role: 'USER',
        status: 'ACTIVE',
        entitlement_type: 'SUFE_FREE',
        quota_remaining: 20,
        created_at: now,
      },
      tokens: {
        access_token: `demo.reg.${Date.now().toString(36)}`,
        refresh_token: 'demo-refresh-token',
        token_type: 'Bearer',
        expires_in: 3600,
      },
    },
  }
}

/** 团队申请：字段校验对齐后端 34-team，成功返回回执编号 */
const submittedContacts = new Set()
function submitJoinApplicationRoute(body = {}) {
  const name = String(body?.name || '').trim()
  if (name.length < 2 || name.length > 20) {
    return { code: 10001, message: '姓名需为 2–20 个字符', data: null, status: 422 }
  }
  const identity = String(body?.student_id_or_department || '').trim()
  if (identity.length < 2 || identity.length > 120) {
    return { code: 10001, message: '请填写学号或院系（不超过 120 个字符）', data: null, status: 422 }
  }
  const roles = Array.isArray(body?.roles) ? body.roles.filter(Boolean) : []
  if (!roles.length) {
    return { code: 10001, message: '请选择至少一个意向角色', data: null, status: 422 }
  }
  const skills = String(body?.skills_experience || '').trim()
  if (skills.length < 10 || skills.length > 200) {
    return { code: 10001, message: '技能与经历需为 10–200 个字符', data: null, status: 422 }
  }
  const weeklyHours = String(body?.weekly_hours || '').trim()
  if (!['5 小时以内', '5–10 小时', '10 小时以上'].includes(weeklyHours)) {
    return { code: 10001, message: '请选择每周可投入时间', data: null, status: 422 }
  }
  const contact = String(body?.contact || '').trim()
  if (contact.length < 3 || contact.length > 120) {
    return { code: 10001, message: '请填写有效的微信或邮箱', data: null, status: 422 }
  }
  if (submittedContacts.has(contact)) {
    return {
      code: 11002,
      message: '该联系方式已提交过申请，我们会在 3 个工作日内回复',
      data: null,
      status: 409,
    }
  }
  const note = String(body?.extra_notes || '').trim()
  if (note.length > 300) {
    return { code: 10001, message: '补充说明需在 300 字以内', data: null, status: 422 }
  }

  submittedContacts.add(contact)
  return {
    code: 0,
    message: 'created',
    data: {
      id: `join-${Date.now().toString(36)}`,
      status: 'PENDING',
      status_label: '待处理',
      created_at: new Date().toISOString(),
    },
  }
}

/** 组装统一响应 */
function respond(code, message, data, status = 200) {
  return new Response(JSON.stringify({ code, message, data }), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

/** 分页：默认每页 5 条 */
function paginate(list, url) {
  const page = Math.max(Number(url.searchParams.get('page')) || 1, 1)
  const pageSize = Math.max(Number(url.searchParams.get('pageSize')) || 5, 1)
  const start = (page - 1) * pageSize
  return { list: list.slice(start, start + pageSize), page, pageSize, total: list.length }
}

/** 空态：列表清空 */
function emptyPage() {
  return { list: [], page: 1, pageSize: 5, total: 0 }
}

/** 邀请码 Mock：学校由邀请码决定，名额为各校独立口径 */
const INVITE_CODE_MOCK = {
  SUFE2026: {
    school_key: 'SUFE',
    school_name: '上海财经大学',
    status: 'ACTIVE',
    seat_limit: 500,
    registered_users: 380,
    seats_remaining: 120,
  },
  BUPT2026: {
    school_key: 'BUPT',
    school_name: '北京邮电大学',
    status: 'ACTIVE',
    seat_limit: 500,
    registered_users: 0,
    seats_remaining: 500,
  },
  WHUT2026: {
    school_key: 'WHUT',
    school_name: '武汉理工大学',
    status: 'ACTIVE',
    seat_limit: 300,
    registered_users: 100,
    seats_remaining: 200,
  },
  WHUTFULL: {
    school_key: 'WHUT',
    school_name: '武汉理工大学',
    status: 'ACTIVE',
    seat_limit: 300,
    registered_users: 300,
    seats_remaining: 0,
  },
  DISABLED2026: {
    school_key: 'SUFE',
    school_name: '上海财经大学',
    status: 'DISABLED',
    seat_limit: 500,
    registered_users: 380,
    seats_remaining: 120,
  },
  // 直属名额已满：用于演示「本轮公测名额已满」（30011）
  BETA2026: {
    school_key: 'SUFE',
    school_name: '上海财经大学',
    status: 'ACTIVE',
    seat_limit: 1000,
    registered_users: 1000,
    seats_remaining: 0,
  },
}

function routeApi(url, scenario, { method = 'GET', body = null } = {}) {
  const path = url.pathname
  const empty = scenario === 'empty'

  if (path === '/api/v1/auth/register' && method === 'POST') {
    return registerByStudentId(body)
  }

  // 报名状态：真实剩余名额与开放状态；empty 场景演示「不限量」（seat_limit = 0）
  if (path === '/api/v1/auth/registration-status' && method === 'GET') {
    return {
      code: 0,
      message: 'ok',
      data: empty
        ? {
            registration_open: true,
            seat_limit: 0,
            registered_users: 12,
            seats_remaining: null,
            invite_code_required: true,
            default_school_code: 'SUFE',
            schools: [
              { school_code: 'SUFE', school_name: '上海财经大学', invite_code_prefix: 'sufe', seat_limit: 0, seats_remaining: null },
              { school_code: 'BUPT', school_name: '北京邮电大学', invite_code_prefix: 'bupt', seat_limit: 0, seats_remaining: null },
              { school_code: 'WHUT', school_name: '武汉理工大学', invite_code_prefix: 'whut', seat_limit: 0, seats_remaining: null },
            ],
          }
        : {
            registration_open: true,
            seat_limit: 1300,
            registered_users: 480,
            seats_remaining: 820,
            invite_code_required: true,
            default_school_code: 'SUFE',
            schools: [
              {
                school_code: 'SUFE',
                school_name: '上海财经大学',
                invite_code_prefix: 'sufe',
                seat_limit: 500,
                registered_users: 380,
                seats_remaining: 120,
              },
              {
                school_code: 'BUPT',
                school_name: '北京邮电大学',
                invite_code_prefix: 'bupt',
                seat_limit: 500,
                registered_users: 0,
                seats_remaining: 500,
              },
              {
                school_code: 'WHUT',
                school_name: '武汉理工大学',
                invite_code_prefix: 'whut',
                seat_limit: 300,
                registered_users: 100,
                seats_remaining: 200,
              },
            ],
          },
    }
  }

  // 用户反馈：提交 / 我的列表 / 管理端列表与状态变更（对齐后端 37-feedback.md）
  if (path === '/api/v1/feedback' && method === 'POST') {
    return { code: 0, message: 'created', data: mockCreateFeedback(body) }
  }
  if (path === '/api/v1/feedback/mine' && method === 'GET') {
    return { code: 0, message: 'ok', data: mockListMineFeedback(url) }
  }
  if (path === '/api/v1/admin/feedback' && method === 'GET') {
    return { code: 0, message: 'ok', data: mockListAdminFeedback(url) }
  }
  const feedbackStatusMatch = /^\/api\/v1\/admin\/feedback\/([^/]+)$/.exec(path)
  if (feedbackStatusMatch && method === 'PATCH') {
    const updated = mockUpdateFeedbackStatus(decodeURIComponent(feedbackStatusMatch[1]), body)
    if (!updated) return { code: 10002, message: '反馈不存在', data: null }
    return { code: 0, message: 'ok', data: updated }
  }

  // 管理员管理：列表 / 按学号授予或变更 / 撤销（对齐后端 36-admin-roles.md）
  if (path === '/api/v1/admin/admins' && method === 'GET') {
    return { code: 0, message: 'ok', data: mockListUsers(url) }
  }
  const adminUserMatch = /^\/api\/v1\/admin\/admins\/([^/]+)$/.exec(path)
  if (adminUserMatch && method === 'PUT') {
    const updated = mockAssignRole({
      ...body,
      student_id: decodeURIComponent(adminUserMatch[1]),
      school_code: body?.school_code,
    })
    return { code: 0, message: 'ok', data: updated }
  }
  if (adminUserMatch && method === 'DELETE') {
    const updated = mockRevokeRole(decodeURIComponent(adminUserMatch[1]))
    if (!updated) return { code: 30002, message: '该学号尚未注册', data: null }
    return { code: 0, message: 'revoked', data: updated }
  }

  // 团队申请（对齐 backend/docs/api/34-team.md；与 api/joinUs.js 同一契约）
  if (path === '/api/v1/team/applications' && method === 'POST') {
    return submitJoinApplicationRoute(body)
  }

  if (path === '/api/v1/dashboard') {
    return {
      code: 0,
      message: 'ok',
      data: {
        // 与真实 /dashboard 保持同结构：统计指标 + 聚合分布 + 采集口径
        metrics: empty ? null : dashboardFixture.metrics,
        market_meta: empty ? null : dashboardFixture.market_meta,
        breakdowns: empty ? null : dashboardFixture.breakdowns,
      },
    }
  }

  if (path === '/api/v1/dashboard/tech-frontier') {
    // 空态严格按契约返回 refreshed_at=null / source=none，不编造条目
    if (empty) {
      return {
        code: 0,
        message: 'ok',
        data: {
          refreshed_at: null,
          window_days: 30,
          new_repos_since: null,
          source: 'none',
          source_note: '技术前沿数据尚未导入；导入后本页会展示 GitHub 近 30 天活跃仓库的聚合分布',
          sample_size: 0,
          top_n: 10,
          aggregates: { languages: [], topics: [], new_repos_30d: 0 },
          items: [],
          page: 1,
          page_size: 6,
          total: 0,
          has_next: false,
        },
      }
    }
    const page = Math.max(Number(url.searchParams.get('page')) || 1, 1)
    const pageSize = Math.max(Number(url.searchParams.get('page_size')) || 6, 1)
    const topN = Math.max(Number(url.searchParams.get('top_n')) || 10, 1)
    const start = (page - 1) * pageSize
    return {
      code: 0,
      message: 'ok',
      data: {
        ...techFrontierFixture,
        top_n: topN,
        aggregates: {
          languages: techFrontierFixture.aggregates.languages.slice(0, topN),
          topics: techFrontierFixture.aggregates.topics.slice(0, topN),
          new_repos_30d: techFrontierFixture.aggregates.new_repos_30d,
        },
        items: techFrontierFixture.items.slice(start, start + pageSize),
        page,
        page_size: pageSize,
        total: techFrontierFixture.items.length,
        has_next: start + pageSize < techFrontierFixture.items.length,
      },
    }
  }

  if (path === '/api/v1/study-plan/plans') {
    const list = empty ? [] : studyFixture.plans
    return { code: 0, message: 'ok', data: empty ? emptyPage() : paginate(list, url) }
  }

  // 学习资源：列表/详情/推荐/URL 导入 + 管理员管理（内存态）
  const learningResult = handleLearningStoreRoute(path, method, body, url, empty)
  if (learningResult) return learningResult

  // 参考数据：中国城市名单（公开只读）
  if (path === '/api/v1/meta/cities' && method === 'GET') {
    return {
      code: 0,
      message: 'ok',
      data: {
        cities: chinaCitiesFixture.cities,
        count: chinaCitiesFixture.cities.length,
        source_note: chinaCitiesFixture.source_note,
      },
    }
  }

  // 社区：camelCase + list/page/pageSize/total，发帖/评论带 moderation 三态
  const communityResult = handleCommunityStoreRoute(path, method, body, url, empty)
  if (communityResult) return communityResult

  // 管理端内容审核：待审队列与人工处置（内存态）
  const moderationResult = handleModerationStoreRoute(path, method, body, url, empty)
  if (moderationResult) return moderationResult

  // 站内 AI 助手：自由问答（会话内存态，刷新后可按 session_id 恢复）
  const assistantResult = handleAssistantStoreRoute(path, method, body, url)
  if (assistantResult) return assistantResult

  if (path === '/api/v1/agent/commands' && method === 'POST') {
    return handleAgentCommandRoute(body)
  }

  if (path === '/api/v1/job-reports') {
    const list = empty
      ? []
      : reportsFixture.reports.map(({ sections: _sections, ...summary }) => summary)
    return { code: 0, message: 'ok', data: empty ? emptyPage() : paginate(list, url) }
  }

  if (path === '/api/v1/job-reports/tasks') {
    return { code: 0, message: 'ok', data: empty ? emptyPage() : paginate(reportsFixture.tasks, url) }
  }

  if (path.startsWith('/api/v1/job-reports/')) {
    const id = path.split('/').pop()
    const report = empty ? null : reportsFixture.reports.find((item) => item.id === id)
    return { code: 0, message: report ? 'ok' : '未找到该报告', data: report || null }
  }

  if (path === '/api/v1/resume') {
    return { code: 0, message: 'ok', data: empty ? null : resumeFixture }
  }

  // 模板目录：与后端 `data.templates` 一致，preview_url 恒为 null
  if (path === '/api/v1/resume-templates' && method === 'GET') {
    return {
      code: 0,
      message: 'ok',
      data: { templates: empty ? [] : resumeTemplatesFixture },
    }
  }

  if (path === '/api/v1/resumes' && method === 'POST') {
    const task = createMockResumeTask(body)
    return {
      code: 0,
      message: 'accepted',
      data: {
        task_id: task.task_id,
        status: task.status,
        poll_url: `/api/v1/resumes/${task.task_id}`,
        quota_remaining: 19,
      },
    }
  }

  const resumeTaskMatch = /^\/api\/v1\/resumes\/([^/]+)$/.exec(path)
  if (resumeTaskMatch && method === 'GET') {
    const task = advanceMockResumeTask(resumeTaskMatch[1])
    if (!task) return { code: 10002, message: '简历任务不存在', data: null }
    return { code: 0, message: 'ok', data: { task: serializeMockTask(task) } }
  }

  if (path === '/api/v1/messages/conversations') {
    const list = empty ? [] : conversationList()
    return { code: 0, message: 'ok', data: { list, total: list.length } }
  }

  if (path.startsWith('/api/v1/messages/conversations/')) {
    // 路径为 /api/v1/messages/conversations/:id，过滤空段后 id 位于第 5 段
    const segments = path.split('/').filter(Boolean)
    const id = segments[4]
    const conversation = empty
      ? null
      : messageStore.conversations.find((item) => item.id === id)

    if (method === 'POST' && segments[5] === 'messages') {
      const result = sendMessageRoute(id, body)
      return { code: result.code, message: result.message, data: result.data }
    }

    if (!conversation) {
      return { code: 0, message: '未找到该会话', data: null }
    }
    // 打开会话即视为已读
    conversation.unread = 0
    return { code: 0, message: 'ok', data: conversation }
  }

  if (path === '/api/v1/ai/config') {
    if (method === 'PUT' || method === 'POST') {
      const { provider = '', baseUrl = '', model = '', apiKey = '' } = body || {}
      aiConfig = {
        configured: true,
        provider: provider || aiConfig?.provider || 'OpenAI 兼容',
        baseUrl,
        model,
        apiKeyTail: String(apiKey).slice(-4) || aiConfig?.apiKeyTail || '----',
        updatedAt: '刚刚',
      }
      return { code: 0, message: 'ok', data: aiConfig }
    }
    if (method === 'DELETE') {
      aiConfig = null
      return { code: 0, message: '已删除', data: null }
    }
    return { code: 0, message: 'ok', data: empty ? null : aiConfig }
  }

  if (path === '/api/v1/ai/test' && method === 'POST') {
    return testAiRoute(body)
  }

  // 每日签到：无请求体，北京时间一天一次
  if (path === '/api/v1/users/me/quota/check-in' && method === 'POST') {
    return checkInRoute()
  }

  // 真实模式个人中心走 /users/me（mock 也实现，便于 mock 与真实同一套面板）
  if (path === '/api/v1/users/me' && method === 'GET') {
    return {
      code: 0,
      message: 'ok',
      data: empty
        ? { user: null }
        : {
            user: {
              ...getUsersMe(),
              quota_remaining: getQuotaCheckIn().remaining,
              checked_in_today: getQuotaCheckIn().date === beijingDate(),
            },
          },
    }
  }

  if (path === '/api/v1/users/me' && method === 'PATCH') {
    const user = getUsersMe()
    PROFILE_PATCH_KEYS.forEach((key) => {
      if (body && Object.prototype.hasOwnProperty.call(body, key)) user[key] = body[key]
    })
    user.updated_at = new Date().toISOString()
    return { code: 0, message: 'ok', data: { user } }
  }

  // 画像子资源：教育经历 / 项目经历 / 技能（内存态，契约同真实接口）
  const profileStoreResult = handleProfileStoreRoute(path, method, body)
  if (profileStoreResult) return profileStoreResult

  if (path === '/api/v1/user-center') {
    if (empty) {
      return {
        code: 0,
        message: 'ok',
        data: {
          profile: null,
          quota: null,
          stats: [],
          notifications: [],
          friends: [],
          entitlement: userCenterFixture.entitlement,
        },
      }
    }
    // 签到后剩余额度即时变化，避免必须刷新页面才能看到新数字
    if (userCenterFixture.quota) {
      return {
        code: 0,
        message: 'ok',
        data: {
          ...userCenterFixture,
          quota: {
            ...userCenterFixture.quota,
            remaining: getQuotaCheckIn().remaining,
            checkedInToday: getQuotaCheckIn().date === beijingDate(),
          },
        },
      }
    }
    return { code: 0, message: 'ok', data: userCenterFixture }
  }

  return { code: 40401, message: `Mock 接口未实现：${path}`, data: null }
}

/**
 * 安装拦截器。只在 main.js 的 DEV 分支调用。
 * 返回卸载函数，便于测试环境清理。
 */
export function installMockFetch() {
  // 生产构建编译期固定关闭：即使该函数被误调用，也不会替换 window.fetch
  if (!import.meta.env.DEV || import.meta.env.PROD) return () => {}
  if (typeof window === 'undefined' || window.__offerpilotMockFetch) return () => {}

  const nativeFetch = window.fetch.bind(window)
  window.__offerpilotMockFetch = true

  window.fetch = async (input, init) => {
    const rawUrl = typeof input === 'string' ? input : input.url
    const url = new URL(rawUrl, window.location.origin)
    if (!url.pathname.startsWith('/api/v1/')) return nativeFetch(input, init)

    const method = String(init?.method || 'GET').toUpperCase()
    let body = null
    if (typeof init?.body === 'string') {
      try {
        body = JSON.parse(init.body)
      } catch {
        body = null
      }
    } else if (typeof FormData !== 'undefined' && init?.body instanceof FormData) {
      body = await parseFormDataBody(init.body)
    }

    const scenario = getScenario()
    if (scenario === 'loading') await delay(4500)
    else if (scenario === 'error') await delay(600)
    else await delay(220)

    if (scenario === 'error') {
      return respond(5001, '模拟服务异常：请切换场景后重试', null, 500)
    }
    if (scenario === 'restricted') {
      return respond(40301, '当前为受限场景：请登录或切换场景', null, 403)
    }

    // 简历产物下载是文件流，不能走 JSON 响应封装
    const resumeFileMatch = /^\/api\/v1\/resumes\/([^/]+)\/files\/(pdf|tex)$/.exec(url.pathname)
    if (method === 'GET' && resumeFileMatch) {
      const task = getResumeTasks().get(resumeFileMatch[1])
      if (!task) return respond(10002, '简历任务不存在', null, 404)
      if (task.status !== 'SUCCEEDED') {
        return respond(10003, '简历尚未生成完成', null, 409)
      }
      const blob =
        resumeFileMatch[2] === 'tex' ? buildMockTex(task) : buildMockPdf(task)
      return new Response(blob, {
        status: 200,
        headers: {
          'Content-Type': blob.type,
          'Content-Disposition': `attachment; filename="resume.${resumeFileMatch[2]}"`,
        },
      })
    }

    // 求职报告 PDF 导出：文件流，不能走 JSON 响应封装（对齐 /reports/{id}/files/pdf）
    const reportExportMatch = /^\/api\/v1\/reports\/([^/]+)\/files\/pdf$/.exec(url.pathname)
    if (method === 'GET' && reportExportMatch) {
      const blob = buildMockPdf({
        template: 'job-report',
        task_id: reportExportMatch[1],
      })
      return new Response(blob, {
        status: 200,
        headers: {
          'Content-Type': 'application/pdf',
          'Content-Disposition': 'attachment; filename="job-report.pdf"',
        },
      })
    }

    const result = routeApi(url, scenario, { method, body })
    const status = result.status || (result.code === 40401 ? 404 : 200)
    return respond(result.code, result.message, result.data, status)
  }

  console.info('[OfferPilot] Mock fetch 已启用，场景：', getScenario())

  return () => {
    window.fetch = nativeFetch
    window.__offerpilotMockFetch = false
  }
}
