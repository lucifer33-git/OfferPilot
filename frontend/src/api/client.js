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
/** 单次请求上限：超时后中止，避免现场网络抖动导致页面一直转圈 */
const REQUEST_TIMEOUT_MS = 10_000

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

export async function request(path, { params, method = 'GET', body, skipUnauthorized = false } = {}) {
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

  // 超时用 AbortController 兜底；浏览器原生不支持时降级为不超时
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
  let timeoutId
  if (controller) {
    init.signal = controller.signal
    timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)
  }

  let response
  try {
    response = await fetch(`${API_PREFIX}${path}${buildQuery(params)}`, init)
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw new ApiError('请求超时，请检查网络后重试', 0)
    }
    throw new ApiError('网络异常，请检查本地服务是否启动', 0)
  } finally {
    clearTimeout(timeoutId)
  }

  // 先处理 HTTP 401：登录接口自身返回 401 时只提示，不触发跳转，避免 /login 自我重定向
  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (response.status === 401) {
    if (!skipUnauthorized) handleUnauthorized()
    throw new ApiError(payload?.message || '登录状态已失效，请重新登录', payload?.code || 40101)
  }

  if (!payload) throw new ApiError('响应格式异常，请稍后重试', response.status)

  if (payload.code !== 0) {
    if (payload.code === 40101) handleUnauthorized()
    throw new ApiError(payload.message || '请求失败，请稍后重试', payload.code)
  }

  return payload.data
}
