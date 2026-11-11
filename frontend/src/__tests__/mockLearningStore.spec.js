import { describe, it, expect } from 'vitest'

import { handleLearningStoreRoute } from '../mocks/learningStore'

function call(path, method = 'GET', body = null, query = '') {
  return handleLearningStoreRoute(path, method, body, new URL(`http://mock.local${path}${query}`))
}

describe('mock 学习资源内存库', () => {
  it('用户端只返回已发布资源，下架后立即消失', () => {
    const before = call('/api/v1/learning/resources')
    expect(before.data.items.length).toBeGreaterThan(0)
    expect(before.data.items.every((item) => item.status === 'PUBLISHED')).toBe(true)

    const target = before.data.items[0]
    const archived = call(`/api/v1/learning/admin/resources/${target.id}`, 'PATCH', {
      status: 'ARCHIVED',
    })
    expect(archived.code).toBe(0)

    const after = call('/api/v1/learning/resources')
    expect(after.data.items.some((item) => item.id === target.id)).toBe(false)
    expect(after.data.total).toBe(before.data.total - 1)

    // 管理端仍可见，并保留归档状态
    const adminList = call('/api/v1/learning/admin/resources', 'GET')
    const adminTarget = adminList.data.items.find((item) => item.id === target.id)
    expect(adminTarget.status).toBe('ARCHIVED')
  })

  it('分类筛选覆盖两个求职方向与四个公共课方向（中文与后端枚举都兼容）', () => {
    const computer = call('/api/v1/learning/resources', 'GET', null, '?category=COMPUTER')
    expect(computer.data.items.every((item) => item.category === '计算机类')).toBe(true)
    const finance = call(
      '/api/v1/learning/resources',
      'GET',
      null,
      '?category=FINANCE_ACCOUNTING',
    )
    expect(finance.data.items.every((item) => item.category === '金融/财会类')).toBe(true)

    const cases = [
      ['ENGLISH_GRAMMAR', '英语语法'],
      ['MATH_CALCULUS', '高等数学'],
      ['MATH_LINEAR_ALGEBRA', '线性代数'],
      ['MATH_PROB_STATS', '概率论与数理统计'],
    ]
    cases.forEach(([key, label]) => {
      const list = call('/api/v1/learning/resources', 'GET', null, `?category=${key}`)
      expect(list.data.total).toBeGreaterThan(0)
      expect(list.data.items.every((item) => item.category === label)).toBe(true)
    })
  })

  it('URL 导入失败返回可读错误码', () => {
    expect(call('/api/v1/learning/references', 'POST', { url: 'not-a-url' }).code).toBe(70014)
    expect(
      call('/api/v1/learning/references', 'POST', { url: 'https://blocked.example/a' }).code,
    ).toBe(70015)
    expect(
      call('/api/v1/learning/references', 'POST', { url: 'https://slow.example/a' }).code,
    ).toBe(70016)
    expect(
      call('/api/v1/learning/references', 'POST', { url: 'https://example.com/large' }).code,
    ).toBe(70017)
  })
})
