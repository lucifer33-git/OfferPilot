import { beforeEach, describe, expect, it, vi } from 'vitest'

// 隔离路由与登录态，只验证请求层的 401 分支
vi.mock('@/router', () => ({ handleUnauthorized: vi.fn() }))

import { request } from '@/api/client'
import { handleUnauthorized } from '@/router'

function mockResponse(status, body, jsonThrows = false) {
  return {
    status,
    ok: status >= 200 && status < 300,
    json: async () => {
      if (jsonThrows) throw new Error('not json')
      return body
    },
  }
}

describe('api client 401 处理', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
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

describe('api client 令牌刷新', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('三个请求同时 401 只触发一次 refresh，刷新后全部重试成功', async () => {
    localStorage.setItem('offerpilot_token', 'old-token')
    localStorage.setItem('offerpilot_refresh_token', 'refresh-1')

    let refreshCalls = 0
    global.fetch = vi.fn(async (url, init) => {
      if (String(url).endsWith('/auth/refresh')) {
        refreshCalls += 1
        return mockResponse(200, {
          code: 0,
          data: { access_token: 'new-token', refresh_token: 'refresh-2' },
        })
      }
      if (init?.headers?.Authorization === 'Bearer old-token') {
        return mockResponse(401, { code: 20003, message: '令牌已过期，请刷新' })
      }
      return mockResponse(200, { code: 0, data: { ok: true } })
    })

    const results = await Promise.all([
      request('/dashboard'),
      request('/users/me'),
      request('/learning/resources'),
    ])

    expect(refreshCalls).toBe(1)
    expect(results).toHaveLength(3)
    expect(localStorage.getItem('offerpilot_token')).toBe('new-token')
    expect(handleUnauthorized).not.toHaveBeenCalled()
  })

  it('刷新接口网络错误时保留登录态，不误判为退出', async () => {
    localStorage.setItem('offerpilot_token', 'old-token')
    localStorage.setItem('offerpilot_refresh_token', 'refresh-1')

    global.fetch = vi.fn(async (url) => {
      if (String(url).endsWith('/auth/refresh')) throw new TypeError('Failed to fetch')
      return mockResponse(401, { code: 20003, message: '令牌已过期，请刷新' })
    })

    await expect(request('/dashboard')).rejects.toMatchObject({ code: 0 })
    expect(handleUnauthorized).not.toHaveBeenCalled()
    expect(localStorage.getItem('offerpilot_token')).toBe('old-token')
  })

  it('刷新接口 5xx 时保留登录态，不当作 401', async () => {
    localStorage.setItem('offerpilot_token', 'old-token')
    localStorage.setItem('offerpilot_refresh_token', 'refresh-1')

    global.fetch = vi.fn(async (url) => {
      if (String(url).endsWith('/auth/refresh')) return mockResponse(502, null)
      return mockResponse(401, { code: 20003, message: '令牌已过期，请刷新' })
    })

    await expect(request('/dashboard')).rejects.toMatchObject({ code: 0 })
    expect(handleUnauthorized).not.toHaveBeenCalled()
    expect(localStorage.getItem('offerpilot_token')).toBe('old-token')
  })
})
