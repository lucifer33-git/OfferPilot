import { beforeEach, describe, expect, it } from 'vitest'

import { handleAgentCommandRoute } from '@/mocks/agentStore'
import { handleCommunityStoreRoute } from '@/mocks/communityStore'
import { currentUser } from '@/composables/useAuth'

function communityRequest(path, method = 'GET', body = null) {
  return handleCommunityStoreRoute(path, method, body, new URL(`http://localhost${path}`))
}

describe('智能体命令 mock', () => {
  it('/help 返回命令清单与技能', () => {
    const result = handleAgentCommandRoute({ command: '/help' })
    expect(result.code).toBe(0)
    expect(result.data.skills.length).toBeGreaterThan(0)
    expect(result.data.answer).toContain('OfferPilot')
  })

  it('未知命令返回 10010 可读原因', () => {
    const result = handleAgentCommandRoute({ command: '/unknown' })
    expect(result.code).toBe(10010)
    expect(result.message).toContain('/help')
  })

  it('未登录访问 /gaps 返回 20001', () => {
    localStorage.clear()
    currentUser.value = null
    const result = handleAgentCommandRoute({ command: '/gaps' })
    expect(result.code).toBe(20001)
    expect(result.message).toContain('登录')
  })

  it('/metric 薪资 返回数据口径条目', () => {
    const result = handleAgentCommandRoute({ command: '/metric 薪资' })
    expect(result.code).toBe(0)
    expect(result.data.intent).toBe('metric')
    expect(result.data.entries.length).toBeGreaterThan(0)
  })

  it('/resources SQL 返回学习资源条目', () => {
    const result = handleAgentCommandRoute({ command: '/resources SQL' })
    expect(result.code).toBe(0)
    expect(result.data.intent).toBe('resources')
    expect(result.data.entries.length).toBeGreaterThan(0)
  })
})

describe('社区列表：自己的待审帖', () => {
  beforeEach(() => {
    localStorage.clear()
    currentUser.value = { id: 'demo-user', nickname: '演示用户' }
  })

  it('allow 直接发布并计入回复数', () => {
    const created = communityRequest('/api/v1/community/posts', 'POST', {
      title: '正常讨论帖',
      body: '这是一条不含敏感信息的正常内容',
      tags: ['讨论'],
    })
    expect(created.data.moderation.decision).toBe('allow')
    expect(created.data.post.status).toBe('PUBLISHED')

    const list = communityRequest('/api/v1/community/posts')
    expect(list.data.list.some((post) => post.id === created.data.post.id)).toBe(true)

    const comment = communityRequest(
      `/api/v1/community/posts/${created.data.post.id}/comments`,
      'POST',
      { body: '这是一条正常评论' },
    )
    expect(comment.data.moderation.decision).toBe('allow')
    const detail = communityRequest(`/api/v1/community/posts/${created.data.post.id}`)
    expect(detail.data.repliesCount).toBeGreaterThan(0)
  })

  it('block 直接拒绝并给出原因', () => {
    const blocked = communityRequest('/api/v1/community/posts', 'POST', {
      title: '#block 违规测试',
      body: '这是一条会被规则拒绝的内容',
      tags: ['测试'],
    })
    expect(blocked.code).toBe(80003)
    expect(blocked.message).toContain('审核未通过')
  })

  it('flag 后列表包含自己的 PENDING 帖，游客列表不包含', () => {
    const created = communityRequest('/api/v1/community/posts', 'POST', {
      title: '#flag 待审核测试',
      body: '这是一条待审核测试内容',
      tags: ['测试'],
    })
    expect(created.data.moderation.decision).toBe('flag')
    const pendingId = created.data.post.id

    const authedList = communityRequest('/api/v1/community/posts')
    expect(authedList.data.list.some((post) => post.id === pendingId && post.status === 'PENDING')).toBe(true)

    // 未登录（或切换账号）时，后端不会返回别人的待审帖
    currentUser.value = null
    const guestList = communityRequest('/api/v1/community/posts')
    expect(guestList.data.list.some((post) => post.id === pendingId)).toBe(false)
  })
})
