/**
 * 站内 AI 助手（自由问答）
 * -------------------------------------------------
 * 契约见 `backend/docs/api/38-assistant.md`：
 * - `POST /assistant/messages`：首轮 `session_id` 传 null，响应带回会话 ID；
 * - `GET /assistant/sessions/{id}/messages`：刷新后恢复最近 `limit` 条历史。
 * 错误码分别给文案：未配置模型（含入口）、过长、超时/上游异常、次数用完、
 * 审核拦截、会话失效（清本地会话）。
 */
import { request } from './client'

/** 单条消息上限，与后端 MAX_MESSAGE_CHARS 一致 */
export const ASSISTANT_MESSAGE_LIMIT = 2000
/** 客户端等待上限略大于后端 25 秒硬超时，超时后提示可重试 */
export const ASSISTANT_TIMEOUT_MS = 30_000

function normalizeMessage(source = {}) {
  return {
    id: source.id || '',
    role: source.role || '',
    content: source.content || '',
    model: source.model ?? null,
    createdAt: source.created_at || source.createdAt || '',
  }
}

/** 发送一条消息；返回本轮会话 ID 与助手回复（失败轮次不落库，可直接重试） */
export async function sendAssistantMessage({ sessionId, message }) {
  const data = await request('/assistant/messages', {
    method: 'POST',
    body: { session_id: sessionId || null, message },
    timeoutMs: ASSISTANT_TIMEOUT_MS,
  })

  return {
    sessionId: data?.session_id || sessionId || '',
    userMessage: normalizeMessage(data?.user_message),
    reply: normalizeMessage(data?.reply),
    model: data?.model || '',
    context: {
      historyMessages: Number(data?.context?.history_messages) || 0,
      knowledgeChunks: Number(data?.context?.knowledge_chunks) || 0,
      promptChars: Number(data?.context?.prompt_chars) || 0,
    },
  }
}

/** 读取会话历史（按时间升序），用于刷新后恢复上一次会话 */
export async function fetchAssistantMessages(sessionId, { limit = 20 } = {}) {
  const data = await request(`/assistant/sessions/${encodeURIComponent(sessionId)}/messages`, {
    params: { limit },
  })

  return {
    session: {
      id: data?.session?.id || sessionId,
      title: data?.session?.title || '',
      messageCount: Number(data?.session?.message_count) || 0,
    },
    messages: (Array.isArray(data?.messages) ? data.messages : []).map(normalizeMessage),
  }
}

/**
 * 错误码 → 结构化文案
 * @returns {{ text: string, retryable: boolean, resetSession: boolean,
 *   action?: { label: string, tab: string } }}
 */
export function describeAssistantError(error) {
  const code = error?.code

  if (code === 100006) {
    return {
      text: '尚未配置 AI 模型，请先在「模型设置」完成配置。',
      retryable: false,
      resetSession: false,
      action: { label: '前往模型设置', tab: 'AI 设置' },
    }
  }
  if (code === 100007 || code === 10001) {
    return {
      text: `消息过长，最多 ${ASSISTANT_MESSAGE_LIMIT} 字符，请精简后再发送。`,
      retryable: false,
      resetSession: false,
    }
  }
  if (code === 100003) {
    return { text: 'AI 服务响应超时，请重试。', retryable: true, resetSession: false }
  }
  if (code === 100002) {
    return { text: '上游 AI 服务异常，请重试。', retryable: true, resetSession: false }
  }
  if (code === 60005) {
    return { text: '今日 AI 调用次数已用完，请明天再来。', retryable: false, resetSession: false }
  }
  if (code === 60009) {
    return {
      text: '平台今日算力已用完，请明天再试。',
      retryable: false,
      resetSession: false,
    }
  }
  if (code === 80003) {
    const raw = error?.message || ''
    // 后端可能只回审核原因（reason_text），也可能已经带完整文案
    const text = raw.includes('审核未通过')
      ? raw
      : `内容审核未通过，已被拦截${raw ? `：${raw}` : ''}`
    return { text, retryable: false, resetSession: false }
  }
  if (code === 100008) {
    return {
      text: '会话不存在或无权访问，已清除本地会话，请重新提问。',
      retryable: false,
      resetSession: true,
    }
  }
  if (code === 100009) {
    return {
      text: 'AI 配置不可用，请重新保存密钥后再试。',
      retryable: false,
      resetSession: false,
      action: { label: '前往模型设置', tab: 'AI 设置' },
    }
  }
  if (code === 60003) {
    return {
      text: 'AI 密钥无效或无权限，请检查「模型设置」中的密钥。',
      retryable: false,
      resetSession: false,
      action: { label: '前往模型设置', tab: 'AI 设置' },
    }
  }
  if (code === 60004) {
    return {
      text: 'AI 模型不存在，请确认「模型设置」中的模型名称。',
      retryable: false,
      resetSession: false,
      action: { label: '前往模型设置', tab: 'AI 设置' },
    }
  }
  if (code === 20001) {
    return {
      text: '登录状态已失效，请重新登录后使用 AI 助手。',
      retryable: false,
      resetSession: false,
    }
  }

  return {
    text: error?.message || 'AI 助手暂时不可用，请稍后重试。',
    retryable: true,
    resetSession: false,
  }
}
