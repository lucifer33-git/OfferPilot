/**
 * 登录/注册回跳地址解析
 * -------------------------------------------------
 * 只接受站内路径，避免开放重定向；指向登录页或注册页时视为未提供。
 */
export function resolveRedirect(rawRedirect, fallback = '/') {
  if (typeof rawRedirect !== 'string') return fallback
  if (!rawRedirect.startsWith('/') || rawRedirect.startsWith('//')) return fallback
  if (rawRedirect.startsWith('/login') || rawRedirect.startsWith('/register')) return fallback
  return rawRedirect
}
