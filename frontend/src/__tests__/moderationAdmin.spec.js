import { beforeEach, describe, expect, it } from 'vitest'

import { describeModerationError } from '@/api/moderation'
import { handleModerationStoreRoute } from '@/mocks/moderationStore'

function request(path, method = 'GET', body = null) {
  return handleModerationStoreRoute(path, method, body, new URL(`http://localhost${path}`))
}

describe('管理端内容审核 mock 与错误文案', () => {
  beforeEach(() => {
    sessionStorage.clear()
  })

  it('80008 提示状态冲突并引导刷新，而不是笼统「操作失败」', () => {
    const message = describeModerationError({ code: 80008, message: '冲突' })
    expect(message).toContain('其他管理员')
    expect(message).toContain('刷新')
  })

  it('默认返回待审帖子，且作者学号已脱敏', () => {
    const result = request('/api/v1/admin/moderation/posts')
    expect(result.code).toBe(0)
    expect(result.data.items.length).toBeGreaterThan(0)
    expect(result.data.items.every((item) => item.status === 'PENDING')).toBe(true)
    expect(result.data.items[0].author.student_id).toContain('*')
  })

  it('学校管理员场景只看本校内容', () => {
    sessionStorage.setItem('offerpilot_mock_scenario', 'school-admin')
    const result = request('/api/v1/admin/moderation/posts')
    expect(result.code).toBe(0)
    expect(result.data.items.every((item) => item.author.school_code === 'SUFE')).toBe(true)
  })

  it('对待审内容直接隐藏返回 409 / 80008', () => {
    const result = request('/api/v1/admin/moderation/posts/mod-post-001', 'PATCH', {
      action: 'HIDE',
      reason: '状态冲突测试',
    })
    expect(result.status).toBe(409)
    expect(result.code).toBe(80008)
  })

  it('驳回缺少理由返回 422 / 10001', () => {
    const result = request('/api/v1/admin/moderation/posts/mod-post-001', 'PATCH', {
      action: 'REJECT',
      reason: '   ',
    })
    expect(result.status).toBe(422)
    expect(result.code).toBe(10001)
  })

  it('驳回成功后落到 REMOVED 并记录 review', () => {
    const result = request('/api/v1/admin/moderation/posts/mod-post-001', 'PATCH', {
      action: 'REJECT',
      reason: '包含外链，驳回',
    })
    expect(result.code).toBe(0)
    expect(result.data.status).toBe('REMOVED')
    expect(result.data.review.action).toBe('REJECT')
    expect(result.data.review.reason).toBe('包含外链，驳回')
  })
})
