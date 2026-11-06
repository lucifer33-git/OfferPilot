/**
 * 深色模式同步（对应规划文档 §3.5）
 * -------------------------------------------------
 * Element Plus 的深色组件变量只在 html.dark 下生效，而本项目"深色跟随系统、不提供手动开关"，
 * 因此这里用 matchMedia 把系统偏好同步成 html.dark 类。
 * 注意：语义色令牌本身已由 tokens.css 的 @media (prefers-color-scheme: dark) 负责切换。
 */

const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')

function syncDarkClass() {
  document.documentElement.classList.toggle('dark', mediaQuery.matches)
}

syncDarkClass()

// 监听系统主题变化；旧版浏览器回退到 addListener
if (typeof mediaQuery.addEventListener === 'function') {
  mediaQuery.addEventListener('change', syncDarkClass)
} else if (typeof mediaQuery.addListener === 'function') {
  mediaQuery.addListener(syncDarkClass)
}
