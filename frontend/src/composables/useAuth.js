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
    currentUser.value = null
    return null
  }

  return token
}

/**
 * 写入登录态（真实接口返回后调用同一方法）。
 * @param {string} token 访问令牌
 * @param {object} user 展示用用户信息
 */
export function setSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
  currentUser.value = user
}

/** 清除登录态（退出登录 / 401 时调用） */
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
  currentUser.value = null
}
