/**
 * 主题切换：日间 / 深蓝夜间
 * -------------------------------------------------
 * - 用户手动切换后写入 localStorage，刷新保持；
 * - 首次访问（无本地存储）跟随系统 prefers-color-scheme；
 * - 同步写入 <html data-theme="dark|light"> 供 tokens.css 切换语义令牌；
 * - 同步 html.dark，让 Element Plus 官方深色变量生效。
 * 只在 <html> 上做标记，组件内不写死夜间颜色。
 */
import { ref } from 'vue'

export const THEME_STORAGE_KEY = 'offerpilot-theme'

const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')

function readStoredTheme() {
  try {
    const value = window.localStorage.getItem(THEME_STORAGE_KEY)
    return value === 'light' || value === 'dark' ? value : null
  } catch {
    // 隐私模式等场景下 localStorage 可能不可用，按"未选择"处理
    return null
  }
}

function systemTheme() {
  return mediaQuery.matches ? 'dark' : 'light'
}

/** 当前生效主题；首次访问取系统偏好 */
export const theme = ref(readStoredTheme() || systemTheme())

function applyTheme(value) {
  const resolved = value === 'dark' ? 'dark' : 'light'
  document.documentElement.dataset.theme = resolved
  document.documentElement.classList.toggle('dark', resolved === 'dark')

  // 移动端浏览器状态栏 / 地址栏颜色跟随主题（页面无该 meta 时忽略）
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute('content', resolved === 'dark' ? '#0a1526' : '#f5f5f7')
}

/** 用户显式选择：写入本地存储，后续不再跟随系统 */
export function setTheme(value) {
  const next = value === 'dark' ? 'dark' : 'light'
  theme.value = next
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, next)
  } catch {
    // 存储失败时仍按本次选择生效，只是刷新后回到系统偏好
  }
  applyTheme(next)
}

export function toggleTheme() {
  setTheme(theme.value === 'dark' ? 'light' : 'dark')
}

export function useTheme() {
  return { theme, setTheme, toggleTheme }
}

applyTheme(theme.value)

// 系统主题变化：仅对"从未手动选择"的用户生效，避免覆盖用户已保存的偏好
function handleSystemChange() {
  if (readStoredTheme()) return
  theme.value = systemTheme()
  applyTheme(theme.value)
}

if (typeof mediaQuery.addEventListener === 'function') {
  mediaQuery.addEventListener('change', handleSystemChange)
} else if (typeof mediaQuery.addListener === 'function') {
  mediaQuery.addListener(handleSystemChange)
}
