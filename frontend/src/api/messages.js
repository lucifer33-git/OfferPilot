/**
 * 私信接口（MVP 轮询，不做 WebSocket）
 * -------------------------------------------------
 * 契约（backend `app/routers/messages.py`）：
 * - GET  /conversations → data.items[]（peer / last_message_preview / unread_count）
 * - POST /conversations { peer_user_id }
 * - GET  /conversations/{id}/messages → data.items[]（按时间倒序，is_mine / body）
 * - POST /conversations/{id}/messages { body } → 201 data.message
 * - POST /conversations/{id}/read
 *
 * 前端组件沿用「会话 + messages[]」视图模型，真实模式在此统一转换；
 * mock 模式继续读 `/messages/conversations` 样本。
 * 发起新会话需要 peer_user_id，用户检索接口尚未发布，暂不提供入口（TODO）。
 */
import { request } from './client'
import { isMockMode } from './market'
import { chatDayLabel, formatChatTime } from '@/utils/datetime'

function avatarTextOf(name) {
  return String(name || '?').slice(0, 1)
}

function normalizeConversation(item) {
  const peer = item.peer || {}
  const name = peer.nickname || '未命名用户'
  return {
    id: item.id,
    name,
    avatarText: avatarTextOf(name),
    // 接口未返回学校与目标岗位，页面据此隐藏该行而不是留空占位
    school: '',
    targetRole: '',
    lastMessage: item.last_message_preview || '',
    updatedAt: formatChatTime(item.last_message_at || item.updated_at),
    unread: item.unread_count || 0,
  }
}

function normalizeMessage(item) {
  return {
    id: item.id,
    sender: item.is_mine ? 'me' : 'them',
    day: chatDayLabel(item.created_at),
    time: formatChatTime(item.created_at),
    content: item.body || '',
    status: 'sent',
  }
}

export async function getConversations({ page = 1, pageSize = 20 } = {}) {
  if (isMockMode()) return request('/messages/conversations', { params: { page, pageSize } })
  const data = await request('/conversations', { params: { page, page_size: pageSize } })
  return {
    list: (data?.items || []).map(normalizeConversation),
    total: data?.total || 0,
  }
}

export async function getConversation(id) {
  if (isMockMode()) return request(`/messages/conversations/${id}`)

  const [listData, messageData] = await Promise.all([
    request('/conversations', { params: { page: 1, page_size: 20 } }),
    request(`/conversations/${id}/messages`, { params: { page: 1, page_size: 50 } }),
  ])
  const meta = (listData?.items || []).find((item) => item.id === id)
  if (!meta) throw Object.assign(new Error('会话不存在或无权访问'), { code: 10002 })

  return {
    ...normalizeConversation(meta),
    // 接口按时间倒序返回，气泡需要正序展示
    messages: (messageData?.items || []).slice().reverse().map(normalizeMessage),
  }
}

export async function sendMessage(conversationId, content) {
  if (isMockMode()) {
    return request(`/messages/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: { content },
    })
  }
  const data = await request(`/conversations/${conversationId}/messages`, {
    method: 'POST',
    body: { body: content },
  })
  return normalizeMessage(data?.message || {})
}

/** 进入会话后标记已读；失败静默，不打断聊天 */
export async function markConversationRead(conversationId) {
  if (isMockMode()) return null
  try {
    return await request(`/conversations/${conversationId}/read`, { method: 'POST' })
  } catch {
    return null
  }
}

export function describeMessageError(error) {
  if (error?.code === 10002) return '会话不存在或无权访问'
  if (error?.code === 10001) return '消息内容不合法，请检查长度'
  if (error?.code === 10004) return '发送过于频繁，请稍后再试'
  return error?.message || '消息操作失败，请稍后重试'
}
