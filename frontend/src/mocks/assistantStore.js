/**
 * 站内 AI 助手 mock（DEV ONLY）
 * -------------------------------------------------
 * 对齐 `backend/docs/api/38-assistant.md`：
 * - `POST /assistant/messages`：校验长度/登录，首轮可新建会话，成功轮次才落库；
 * - `GET /assistant/sessions/{id}/messages?limit=`：按时间升序返回最近 N 条。
 * 会话写入 sessionStorage，刷新页面后仍可恢复，便于本地验证。
 * 特殊分支用 `__assistant` 参数或 sessionStorage `offerpilot_mock_assistant_case`：
 * no-config | quota | upstream | timeout | moderate | missing
 */
import { getToken } from '@/composables/useAuth'

const STORAGE_KEY = 'offerpilot_mock_assistant_sessions'
const CASE_KEY = 'offerpilot_mock_assistant_case'
const MAX_MESSAGE_CHARS = 2000
const MAX_RAW_CHARS = 5000
const MAX_HISTORY_LIMIT = 50
const DEFAULT_HISTORY_LIMIT = 20

let sessions = null
let messageSeq = 0

function getSessions() {
  if (sessions) return sessions
  sessions = new Map()
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || '{}')
    Object.entries(saved).forEach(([id, session]) => {
      if (session && Array.isArray(session.messages)) sessions.set(id, session)
    })
  } catch {
    sessions = new Map()
  }
  return sessions
}

function persistSessions() {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(Object.fromEntries(getSessions())))
  } catch {
    // 隐私模式不可写时忽略，刷新后历史会丢失，仅影响本地演示
  }
}

function getAssistantCase() {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get('__assistant')
    return (fromUrl || sessionStorage.getItem(CASE_KEY) || '').trim()
  } catch {
    return ''
  }
}

function fail(code, message, status) {
  return { code, message, data: null, status }
}

function nowIso() {
  return new Date().toISOString()
}

function createMessage(role, content, model = null) {
  messageSeq += 1
  return {
    id: `mock-assistant-msg-${Date.now()}-${messageSeq}`,
    role,
    content,
    model,
    created_at: nowIso(),
  }
}

function createSession(text) {
  const id = `mock-assistant-${Date.now()}-${getSessions().size + 1}`
  const session = {
    id,
    title: text.slice(0, 20) || '新会话',
    message_count: 0,
    created_at: nowIso(),
    updated_at: nowIso(),
    messages: [],
  }
  getSessions().set(id, session)
  return session
}

/** 特殊错误分支：方便本地逐条核对文案 */
function caseError(assistantCase) {
  if (assistantCase === 'no-config') {
    return fail(100006, '尚未配置 AI 模型，请先在个人中心完成配置', 409)
  }
  if (assistantCase === 'quota') {
    return fail(60005, 'AI 调用额度已达上限', 429)
  }
  if (assistantCase === 'upstream') {
    return fail(100002, '上游 AI 服务返回异常', 502)
  }
  if (assistantCase === 'timeout') {
    return fail(100003, '上游 AI 服务超时', 504)
  }
  if (assistantCase === 'moderate') {
    return fail(80003, '涉及违规关键词', 422)
  }
  return null
}

function handleSend(body) {
  if (!getToken()) return fail(20001, '请先登录后使用 AI 助手', 401)

  const raw = String(body?.message ?? '')
  const text = raw.trim()
  if (!text) return fail(10001, '消息内容不能为空', 422)
  if (raw.length > MAX_RAW_CHARS) {
    return fail(10001, '消息长度超出上限（最多 2000 字符）', 422)
  }
  if (text.length > MAX_MESSAGE_CHARS) {
    return fail(100007, '消息长度超出上限（最多 2000 字符）', 422)
  }

  const assistantCase = getAssistantCase()
  const special = caseError(assistantCase)
  if (special) return special

  const providedId = String(body?.session_id || '')
  let session = null
  if (providedId) {
    session = getSessions().get(providedId)
    // 不存在 / 越权 / 演示会话失效统一 100008
    if (!session || assistantCase === 'missing') {
      return fail(100008, '会话不存在或无权访问', 404)
    }
  } else {
    session = createSession(text)
  }

  const historyMessages = Math.min(session.messages.length, 20)
  const shortText = text.length > 120 ? `${text.slice(0, 120)}…` : text
  const replyText =
    `收到你的问题：「${shortText}」\n\n` +
    '这是本地 mock 回复。接入真实后端后，将由你在「模型设置」中配置的模型回答；' +
    '失败轮次不会写入历史。'

  const userMessage = createMessage('user', text)
  const reply = createMessage('assistant', replyText, 'mock:demo-model')
  session.messages.push(userMessage, reply)
  session.message_count += 2
  session.updated_at = nowIso()
  if (session.message_count === 2) session.title = text.slice(0, 20) || '新会话'
  persistSessions()

  return {
    code: 0,
    message: 'ok',
    data: {
      session_id: session.id,
      user_message: userMessage,
      reply,
      model: 'mock:demo-model',
      context: {
        history_messages: historyMessages,
        knowledge_chunks: 1,
        prompt_chars: text.length + replyText.length + 200,
      },
      usage: {
        input_tokens_est: Math.ceil((text.length + 400) / 2),
        output_tokens: Math.ceil(replyText.length / 2),
      },
    },
  }
}

function handleHistory(sessionId, url) {
  if (!getToken()) return fail(20001, '请先登录后使用 AI 助手', 401)
  if (getAssistantCase() === 'missing') {
    return fail(100008, '会话不存在或无权访问', 404)
  }
  const session = getSessions().get(sessionId)
  if (!session) return fail(100008, '会话不存在或无权访问', 404)

  const parsed = Number(url?.searchParams?.get('limit') || DEFAULT_HISTORY_LIMIT)
  const limit = Number.isFinite(parsed)
    ? Math.min(Math.max(Math.trunc(parsed), 1), MAX_HISTORY_LIMIT)
    : DEFAULT_HISTORY_LIMIT

  return {
    code: 0,
    message: 'ok',
    data: {
      session: {
        id: session.id,
        title: session.title,
        message_count: session.message_count,
        created_at: session.created_at,
        updated_at: session.updated_at,
      },
      messages: session.messages.slice(-limit),
    },
  }
}

/** 处理 /api/v1/assistant/* 路由；未命中返回 null */
export function handleAssistantStoreRoute(path, method, body, url) {
  if (path === '/api/v1/assistant/messages' && method === 'POST') {
    return handleSend(body)
  }
  const match = /^\/api\/v1\/assistant\/sessions\/([^/]+)\/messages$/.exec(path)
  if (match && method === 'GET') {
    return handleHistory(decodeURIComponent(match[1]), url)
  }
  return null
}

/** 测试用：清空内存会话与持久化副本 */
export function resetAssistantStore() {
  sessions = new Map()
  messageSeq = 0
  try {
    sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // 忽略不可写场景
  }
}
