/** 日期时间展示工具：接口统一返回 ISO 字符串，这里只做本地时区格式化。 */

function safeDate(value) {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

const pad = (value) => String(value).padStart(2, '0')

/** YYYY-MM-DD；无法解析时返回占位符 */
export function formatDate(value, fallback = '—') {
  const date = safeDate(value)
  if (!date) return fallback
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

/** YYYY-MM-DD HH:mm */
export function formatDateTime(value, fallback = '—') {
  const date = safeDate(value)
  if (!date) return fallback
  return `${formatDate(value)} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/** 会话列表时间：当天显示 HH:mm，其余显示 M月D日 */
export function formatChatTime(value) {
  const date = safeDate(value)
  if (!date) return ''
  const now = new Date()
  const sameDay =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate()
  if (sameDay) return `${pad(date.getHours())}:${pad(date.getMinutes())}`
  return `${date.getMonth() + 1}月${date.getDate()}日`
}

/** 消息分组日期：今天 / 昨天 / M月D日 */
export function chatDayLabel(value) {
  const date = safeDate(value)
  if (!date) return '未知日期'
  const now = new Date()
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const diff = Math.floor((start - new Date(date.getFullYear(), date.getMonth(), date.getDate())) / 86400000)
  if (diff === 0) return '今天'
  if (diff === 1) return '昨天'
  return `${date.getMonth() + 1}月${date.getDate()}日`
}
