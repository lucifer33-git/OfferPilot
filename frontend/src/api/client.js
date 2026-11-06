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

export async function request(
  path,
  { params, method = 'GET', body, headers: extraHeaders, skipUnauthorized = false } = {},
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

  // 204 无响应体（删除教育/项目经历等接口）：直接视为成功，避免误报「响应格式异常」
  if (response.status === 204) return null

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
export async function downloadFile(path, fallbackName = 'download', { method = 'GET' } = {}) {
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
    if (payload?.code === 40101) handleUnauthorized()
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
