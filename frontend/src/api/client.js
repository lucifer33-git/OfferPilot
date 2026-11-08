/**
 * 轻量请求封装
 * -------------------------------------------------
 * - 统一前缀 /api/v1，自动注入 Authorization: Bearer <token>；
 * - 统一处理 { code, message, data } 协议；
 * - code !== 0 时抛出 ApiError，页面据此渲染错误态；
 * - 401 / 40101 先静默刷新并重放原请求；刷新令牌真正失效才交给 router 的
 *   handleUnauthorized() 统一清理并跳登录。
 */
import { handleUnauthorized } from '@/router'
import {
  getRefreshToken,
  getToken,
  getTokenExpiresAt,
  updateTokens,
} from '@/composables/useAuth'

const API_PREFIX = '/api/v1'
/** 单次请求上限：超时后中止，避免现场网络抖动导致页面一直转圈 */
const REQUEST_TIMEOUT_MS = 10_000
/** 刷新令牌请求上限：避免登录态恢复拖死页面 */
const REFRESH_TIMEOUT_MS = 8_000

/**
 * 单飞刷新：并发 401 只允许一个 refresh 在飞，其余请求等待同一个结果。
 * 避免多个请求同时刷新导致令牌轮换互相失效（后端 rotation + 宽限期）。
 */
let refreshPromise = null

/**
 * 静默刷新访问令牌。
 * - invalid：刷新令牌无效/已撤销（HTTP 401 或 20004），需要重新登录；
 * - missing：本地没有刷新令牌（旧会话或演示登录），按失效处理；
 * - transient：网络错误 / 5xx / 响应异常，保留登录态，提示稍后重试；
 * - ok：刷新成功，已更新本地令牌。
 * @returns {Promise<'ok'|'invalid'|'missing'|'transient'>}
 */
function refreshSession() {
  if (refreshPromise) return refreshPromise
  const refreshToken = getRefreshToken()
  if (!refreshToken) return Promise.resolve('missing')

  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
  let timeoutId
  if (controller) {
    timeoutId = setTimeout(() => controller.abort(), REFRESH_TIMEOUT_MS)
  }

  refreshPromise = (async () => {
    try {
      const response = await fetch(`${API_PREFIX}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
        signal: controller?.signal,
      })
      let payload = null
      try {
        payload = await response.json()
      } catch {
        payload = null
      }
      // 401 / 20004：刷新令牌无效；403 / 20006：账号被禁用，同样需要重新登录
      if (
        response.status === 401 ||
        payload?.code === 20004 ||
        (response.status === 403 && payload?.code === 20006)
      ) {
        return 'invalid'
      }
      if (!response.ok || payload?.code !== 0) return 'transient'
      const accessToken = payload?.data?.access_token
      if (!accessToken) return 'invalid'
      updateTokens(
        accessToken,
        payload?.data?.refresh_token || refreshToken,
        payload?.data?.expires_in,
      )
      return 'ok'
    } catch {
      return 'transient'
    } finally {
      clearTimeout(timeoutId)
      refreshPromise = null
    }
  })()

  return refreshPromise
}

/**
 * 页面从后台恢复时，若 access token 已过期或 60 秒内过期，提前静默续期，
 * 避免长时间挂起后回来的第一批请求先撞 401（失败时保持登录态，交给后续 401 兜底）。
 * 失效时间来自登录/刷新响应的 expires_in，不解析 JWT 内容。
 */
function refreshIfTokenExpiring() {
  if (typeof document === 'undefined' || document.visibilityState !== 'visible') return
  if (!getToken() || !getRefreshToken()) return
  const expiresAt = getTokenExpiresAt()
  if (!expiresAt || expiresAt - Date.now() > 60_000) return
  refreshSession()
}

if (typeof document !== 'undefined') {
  document.addEventListener('visibilitychange', refreshIfTokenExpiring)
}

/**
 * 401 恢复：刷新成功则返回（调用方重试原请求）；
 * 刷新令牌失效才清理并跳登录；网络/5xx 只提示，不主动登出。
 */
async function recoverFromUnauthorized() {
  const result = await refreshSession()
  if (result === 'ok') return
  if (result === 'transient') {
    throw new ApiError('网络异常，登录状态刷新失败，请稍后重试', 0)
  }
  handleUnauthorized()
  throw new ApiError('登录状态已失效，请重新登录', 40101)
}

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

export async function request(
  path,
  {
    params,
    method = 'GET',
    body,
    headers: extraHeaders,
    skipUnauthorized = false,
    // 单次请求超时：默认 10s；AI 助手等长耗时接口可单独放宽
    timeoutMs = REQUEST_TIMEOUT_MS,
    // 内部标记：401 刷新后只重试一次，避免死循环
    retried = false,
  } = {},
) {
  const headers = { ...extraHeaders }
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
  if (body && !isFormData) headers['Content-Type'] = 'application/json'
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  const init = {
    method,
    headers: Object.keys(headers).length ? headers : undefined,
  }
  // GET 请求不允许携带 body；FormData 交给浏览器自动生成 boundary
  if (method !== 'GET' && body) init.body = isFormData ? body : JSON.stringify(body)

  // 超时用 AbortController 兜底；浏览器原生不支持时降级为不超时
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
  let timeoutId
  if (controller) {
    init.signal = controller.signal
    timeoutId = setTimeout(() => controller.abort(), timeoutMs)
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

  // 204 无响应体（删除教育/项目经历等接口）：直接视为成功，避免误报「响应格式异常」
  if (response.status === 204) return null

  // 先处理 HTTP 401：登录接口自身返回 401 时只提示，不触发跳转，避免 /login 自我重定向
  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  const options = {
    params,
    method,
    body,
    headers: extraHeaders,
    skipUnauthorized,
    timeoutMs,
    retried,
  }

  if (response.status === 401) {
    if (!skipUnauthorized && !retried) {
      // 其他请求已经把令牌刷新过：直接用新令牌重试，避免再触发一次 refresh
      if (getToken() && getToken() !== token) {
        return request(path, { ...options, retried: true })
      }
      await recoverFromUnauthorized()
      return request(path, { ...options, retried: true })
    }
    if (!skipUnauthorized) handleUnauthorized()
    throw new ApiError(payload?.message || '登录状态已失效，请重新登录', payload?.code || 40101)
  }

  if (!payload) throw new ApiError('响应格式异常，请稍后重试', response.status)

  if (payload.code !== 0) {
    if (payload.code === 40101 && !skipUnauthorized && !retried) {
      if (getToken() && getToken() !== token) {
        return request(path, { ...options, retried: true })
      }
      await recoverFromUnauthorized()
      return request(path, { ...options, retried: true })
    }
    if (payload.code === 40101 && !skipUnauthorized) handleUnauthorized()
    throw new ApiError(payload.message || '请求失败，请稍后重试', payload.code)
  }

  return payload.data
}

/** 从 Content-Disposition 里解析文件名（后端固定 resume.pdf / resume.tex） */
function resolveFilename(disposition, fallback) {
  if (!disposition) return fallback
  const match = /filename="?([^";]+)"?/i.exec(disposition)
  return match?.[1] || fallback
}

/**
 * 文件流下载（PDF / .tex）
 * -------------------------------------------------
 * 与 `request()` 不同：后端返回 `FileResponse` 二进制而不是 JSON 信封，
 * 因此单独用 fetch 读 blob，再通过 object URL 触发浏览器保存。
 * 鉴权、超时与 401 处理保持一致。
 */
export async function downloadFile(
  path,
  fallbackName = 'download',
  { method = 'GET', retried = false } = {},
) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
  let timeoutId
  if (controller) {
    timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)
  }

  let response
  try {
    response = await fetch(`${API_PREFIX}${path}`, {
      method,
      headers,
      signal: controller?.signal,
    })
  } catch (err) {
    if (err?.name === 'AbortError') throw new ApiError('下载超时，请检查网络后重试', 0)
    throw new ApiError('网络异常，文件下载失败', 0)
  } finally {
    clearTimeout(timeoutId)
  }

  if (response.status === 401) {
    // 下载与普通请求共用同一套单飞刷新，避免下载失败时直接登出
    if (!retried) {
      // 其他请求已刷新过令牌时直接重试，避免重复 refresh
      if (getToken() && getToken() !== token) {
        return downloadFile(path, fallbackName, { method, retried: true })
      }
      await recoverFromUnauthorized()
      return downloadFile(path, fallbackName, { method, retried: true })
    }
    handleUnauthorized()
    throw new ApiError('登录状态已失效，请重新登录', 40101)
  }

  if (!response.ok) {
    // 409（尚未生成完成）/ 404（任务不存在或非本人）都会带 JSON 错误信封
    let payload = null
    try {
      payload = await response.clone().json()
    } catch {
      payload = null
    }
    if (payload?.code === 40101) {
      if (!retried) {
        if (getToken() && getToken() !== token) {
          return downloadFile(path, fallbackName, { method, retried: true })
        }
        await recoverFromUnauthorized()
        return downloadFile(path, fallbackName, { method, retried: true })
      }
      handleUnauthorized()
    }
    throw new ApiError(
      payload?.message || `文件下载失败（HTTP ${response.status}）`,
      payload?.code || response.status,
    )
  }

  const filename = resolveFilename(
    response.headers.get('Content-Disposition'),
    fallbackName,
  )
  const blob = await response.blob()
  const objectUrl = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = objectUrl
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  // 延迟释放，避免部分浏览器取消下载
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1500)
  return { filename, size: blob.size }
}
