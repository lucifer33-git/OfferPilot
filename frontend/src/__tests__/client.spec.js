import { beforeEach, describe, expect, it, vi } from 'vitest'

// 隔离路由与登录态，只验证请求层的 401 分支
vi.mock('@/router', () => ({ handleUnauthorized: vi.fn() }))

import { request } from '@/api/client'
import { handleUnauthorized } from '@/router'

function mockResponse(status, body, jsonThrows = false) {
  return {
    status,
    json: async () => {
      if (jsonThrows) throw new Error('not json')
      return body
    },
  }
}

describe('api client 401 处理', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('HTTP 401 时清理登录态并抛出可读错误', async () => {
    global.fetch = vi.fn().mockResolvedValue(mockResponse(401, { code: 40101, message: '登录已失效' }))

    await expect(request('/dashboard')).rejects.toMatchObject({ code: 40101 })
    expect(handleUnauthorized).toHaveBeenCalledTimes(1)
  })

  it('401 响应体非 JSON 时仍触发统一处理', async () => {
    global.fetch = vi.fn().mockResolvedValue(mockResponse(401, null, true))

    await expect(request('/dashboard')).rejects.toMatchObject({ code: 40101 })
    expect(handleUnauthorized).toHaveBeenCalledTimes(1)
  })

  it('登录接口 401 不触发全局跳转', async () => {
    global.fetch = vi.fn().mockResolvedValue(mockResponse(401, { code: 40101, message: '账号或密码错误' }))

    await expect(
      request('/auth/login', { method: 'POST', body: {}, skipUnauthorized: true }),
    ).rejects.toMatchObject({ code: 40101 })
    expect(handleUnauthorized).not.toHaveBeenCalled()
  })

  it('业务码 40101 同样触发统一处理', async () => {
    global.fetch = vi.fn().mockResolvedValue(mockResponse(200, { code: 40101, message: '登录已失效' }))

    await expect(request('/dashboard')).rejects.toMatchObject({ code: 40101 })
    expect(handleUnauthorized).toHaveBeenCalledTimes(1)
  })
})
