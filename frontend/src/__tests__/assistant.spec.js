/**
 * 站内 AI 助手：错误码文案 + mock 会话流
 * -------------------------------------------------
 * 覆盖用户要求：错误码分开文案（100006/100007/100003/100002/60005/80003/100008），
 * 首轮回传 session_id、历史读取与会话失效。
 */
import { beforeEach, describe, expect, it } from 'vitest'

import { describeAssistantError } from '@/api/assistant'
import { handleAssistantStoreRoute, resetAssistantStore } from '@/mocks/assistantStore'

const CASE_KEY = 'offerpilot_mock_assistant_case'

function route(path, method = 'GET', body = null, search = '') {
  return handleAssistantStoreRoute(path, method, body, new URL(`http://localhost${path}${search}`))
}

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  resetAssistantStore()
  localStorage.setItem('offerpilot_token', 'test-token')
})

describe('助手错误码文案', () => {
  it('未配置模型给可点的模型设置入口', () => {
    const info = describeAssistantError({ code: 100006, message: '尚未配置 AI 模型' })
    expect(info.text).toContain('模型设置')
    expect(info.action).toEqual({ label: '前往模型设置', tab: 'AI 设置' })
    expect(info.retryable).toBe(false)
  })

  it('消息过长提示 2000 字上限', () => {
    expect(describeAssistantError({ code: 100007 }).text).toContain('2000')
    expect(describeAssistantError({ code: 10001 }).text).toContain('2000')
  })

  it('超时与上游异常可重试', () => {
    expect(describeAssistantError({ code: 100003 }).retryable).toBe(true)
    expect(describeAssistantError({ code: 100002 }).retryable).toBe(true)
  })

  it('次数用完、平台预算耗尽、审核拦截与会话失效分开处理', () => {
    expect(describeAssistantError({ code: 60005 }).text).toContain('明天')
    expect(describeAssistantError({ code: 60009 }).text).toContain('平台今日算力已用完')
    expect(describeAssistantError({ code: 60009 }).retryable).toBe(false)
    expect(describeAssistantError({ code: 80003, message: '涉及违规关键词' }).text).toContain(
      '涉及违规关键词',
    )
    expect(describeAssistantError({ code: 100008 }).resetSession).toBe(true)
  })
})

describe('助手会话 mock', () => {
  it('首轮创建会话，后续轮次沿用同一 session_id', () => {
    const first = route('/api/v1/assistant/messages', 'POST', {
      message: '券商行研实习怎么准备？',
    })
    expect(first.code).toBe(0)
    const sessionId = first.data.session_id
    expect(sessionId).toBeTruthy()

    const second = route('/api/v1/assistant/messages', 'POST', {
      session_id: sessionId,
      message: '再具体一点',
    })
    expect(second.code).toBe(0)
    expect(second.data.session_id).toBe(sessionId)

    const history = route(`/api/v1/assistant/sessions/${sessionId}/messages`)
    expect(history.code).toBe(0)
    expect(history.data.messages.map((item) => item.role)).toEqual([
      'user',
      'assistant',
      'user',
      'assistant',
    ])
  })

  it('历史按最近 limit 条正序返回', () => {
    const first = route('/api/v1/assistant/messages', 'POST', { message: '第一条' })
    route('/api/v1/assistant/messages', 'POST', {
      session_id: first.data.session_id,
      message: '第二条',
    })
    const history = route(
      `/api/v1/assistant/sessions/${first.data.session_id}/messages`,
      'GET',
      null,
      '?limit=2',
    )
    expect(history.data.messages).toHaveLength(2)
    expect(history.data.messages[1].content).toContain('第二条')
  })

  it('空消息与超长消息分别返回 10001 / 100007', () => {
    expect(route('/api/v1/assistant/messages', 'POST', { message: '   ' }).code).toBe(10001)
    expect(route('/api/v1/assistant/messages', 'POST', { message: 'x'.repeat(2001) }).code).toBe(
      100007,
    )
  })

  it('会话不存在返回 100008', () => {
    const result = route('/api/v1/assistant/sessions/not-exist/messages')
    expect(result.code).toBe(100008)
  })

  it('未配置模型分支返回 100006', () => {
    sessionStorage.setItem(CASE_KEY, 'no-config')
    const result = route('/api/v1/assistant/messages', 'POST', { message: '你好' })
    expect(result.code).toBe(100006)
  })
})
