/**
 * 轻量请求封装
 * -------------------------------------------------
 * - 统一前缀 /api/v1，自动注入 Authorization: Bearer <token>；
 * - 统一处理 { code, message, data } 协议；
 * - code !== 0 时抛出 ApiError，页面据此渲染错误态；
 * - 401 / 40101 交给 router 的 handleUnauthorized() 统一清理并跳登录。
 */
import { handleUnauthorized } from '@/router'
import { getToken } from '@/composables/useAuth'

const API_PREFIX = '/api/v1'

export class ApiError extends Error {
  constructor(message, code) {
    super(message)
    this.name = 'ApiError'
    this.code = code
  }
}

/** 组装查询串，忽略空值 */
function buildQuery(params = {}) {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return
    search.set(key, String(value))
  })
  const query = search.toString()
  return query ? `?${query}` : ''
}

export async function request(path, { params, method = 'GET', body } = {}) {
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  const init = {
    method,
    headers: Object.keys(headers).length ? headers : undefined,
  }
  // GET 请求不允许携带 body
  if (method !== 'GET' && body) init.body = JSON.stringify(body)

  let response
  try {
    response = await fetch(`${API_PREFIX}${path}${buildQuery(params)}`, init)
  } catch {
    throw new ApiError('网络异常，请检查本地服务是否启动', 0)
  }

  let payload
  try {
    payload = await response.json()
  } catch {
    throw new ApiError('响应格式异常，请稍后重试', response.status)
  }

  if (payload.code !== 0) {
    if (payload.code === 40101 || response.status === 401) handleUnauthorized()
    throw new ApiError(payload.message || '请求失败，请稍后重试', payload.code)
  }

  return payload.data
}
