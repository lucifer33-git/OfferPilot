/**
 * 登录态工具（仅 UI 占位，不代表真实权限模型）
 * -------------------------------------------------
 * - 访客可以浏览全部页面；令牌只影响"页面内需要登录的操作"是否被放行。
 * - 演示账号仅在开发模式可用：令牌统一带 `demo.` 前缀，
 *   生产构建下 getToken() 会直接拒绝并清理这类令牌，避免本地手动写入伪装登录。
 * - 真正的登录接口与 401 处理待接入（见 router/index.js 的 handleUnauthorized）。
 */
import { shallowRef } from 'vue'

const TOKEN_KEY = 'offerpilot_token'
const USER_KEY = 'offerpilot_user'
const REFRESH_KEY = 'offerpilot_refresh_token'
/** access token 失效时间戳（由登录/刷新响应的 expires_in 计算，不解析 JWT 内容） */
const EXPIRES_KEY = 'offerpilot_token_expires_at'

/** 演示令牌前缀：生产环境一律视为无效 */
export const DEMO_TOKEN_PREFIX = 'demo.'

/** 读取本地缓存的用户信息 */
function readUser() {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

/** 当前用户（响应式）：访客为 null，工具栏等组件可直接消费 */
export const currentUser = shallowRef(readUser())

/**
 * 读取有效令牌。
 * 生产构建中，带 demo. 前缀的令牌会被清掉并返回 null（防止演示逻辑变成后门）。
 */
export function getToken() {
  const token = localStorage.getItem(TOKEN_KEY)
  if (!token) return null

  if (token.startsWith(DEMO_TOKEN_PREFIX) && !import.meta.env.DEV) {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
    localStorage.removeItem(REFRESH_KEY)
    localStorage.removeItem(EXPIRES_KEY)
    currentUser.value = null
    return null
  }

  return token
}

/** 读取刷新令牌（用于 access token 过期后静默续期） */
export function getRefreshToken() {
  return localStorage.getItem(REFRESH_KEY)
}

/** 读取本地缓存的最新用户对象（登录响应写入；切换账号后以此为准） */
export function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null')
  } catch {
    return null
  }
}

/** 读取 access token 失效时间戳（毫秒）；未知时返回 0 */
export function getTokenExpiresAt() {
  const value = Number(localStorage.getItem(EXPIRES_KEY))
  return Number.isFinite(value) && value > 0 ? value : 0
}

/** 刷新成功后只更新令牌，保留本地缓存的用户信息 */
export function updateTokens(token, refreshToken, expiresIn) {
  localStorage.setItem(TOKEN_KEY, token)
  if (refreshToken) localStorage.setItem(REFRESH_KEY, refreshToken)
  const seconds = Number(expiresIn)
  if (Number.isFinite(seconds) && seconds > 0) {
    localStorage.setItem(EXPIRES_KEY, String(Date.now() + seconds * 1000))
  } else {
    localStorage.removeItem(EXPIRES_KEY)
  }
}

/**
 * 写入登录态（真实接口返回后调用同一方法）。
 * @param {string} token 访问令牌
 * @param {object} user 展示用用户信息
 * @param {string} [refreshToken] 刷新令牌；缺省时清掉旧刷新令牌，避免跨账号串用
 * @param {number} [expiresIn] access token 有效秒数（来自 tokens.expires_in）
 */
export function setSession(token, user, refreshToken, expiresIn) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
  if (refreshToken) localStorage.setItem(REFRESH_KEY, refreshToken)
  else localStorage.removeItem(REFRESH_KEY)
  const seconds = Number(expiresIn)
  if (Number.isFinite(seconds) && seconds > 0) {
    localStorage.setItem(EXPIRES_KEY, String(Date.now() + seconds * 1000))
  } else {
    localStorage.removeItem(EXPIRES_KEY)
  }
  currentUser.value = user
}

/** 清除登录态（退出登录 / 401 时调用） */
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
  localStorage.removeItem(REFRESH_KEY)
  localStorage.removeItem(EXPIRES_KEY)
  currentUser.value = null
}

/**
 * 局部更新本地缓存的用户信息。
 * 资料保存成功后调用，让工具栏头像/昵称与个人中心摘要同步刷新，无需重新登录。
 */
export function updateCurrentUser(patch) {
  if (!patch) return
  const next = { ...currentUser.value, ...patch }
  localStorage.setItem(USER_KEY, JSON.stringify(next))
  currentUser.value = next
}
