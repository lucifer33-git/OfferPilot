/**
 * Mock 场景切换（DEV ONLY）
 * -------------------------------------------------
 * 支持 normal / empty / loading / error / restricted / admin / incomplete 场景。
 * 优先级：URL 上的 __scenario > sessionStorage > normal。
 *
 * 生产构建编译期剔除：场景列表为空，getScenario 固定返回 normal，
 * setScenario 为空操作；因此手动改 URL 参数或 sessionStorage 都无法激活 mock。
 * 仅在开发模式被 main.js 动态引入；生产包不会包含本模块调用。
 */
export const MOCK_SCENARIOS = import.meta.env.DEV
  ? [
      { value: 'normal', label: '正常' },
      { value: 'empty', label: '空态' },
      { value: 'loading', label: '加载中' },
      { value: 'error', label: '错误' },
      { value: 'restricted', label: '受限' },
      // 仅用于本地验证管理员入口：/users/me 返回 role=SUPER_ADMIN
      { value: 'admin', label: '超级管理员' },
      // 仅用于本地验证学校管理员：/users/me 返回 role=SCHOOL_ADMIN
      { value: 'school-admin', label: '学校管理员' },
      // 仅用于本地验证简历页资料完整度提示：/users/me 返回 profile_completeness=20
      { value: 'incomplete', label: '资料不完整' },
    ]
  : []

const STORAGE_KEY = 'offerpilot_mock_scenario'
const VALID = new Set(MOCK_SCENARIOS.map((item) => item.value))

/** 读取当前场景；刷新页面后仍保留 */
export function getScenario() {
  // 生产构建固定为 normal，不读 URL，也不读 sessionStorage
  if (!import.meta.env.DEV) return 'normal'
  try {
    const fromUrl = new URLSearchParams(window.location.search).get('__scenario')
    if (VALID.has(fromUrl)) {
      sessionStorage.setItem(STORAGE_KEY, fromUrl)
      return fromUrl
    }
    const stored = sessionStorage.getItem(STORAGE_KEY)
    return VALID.has(stored) ? stored : 'normal'
  } catch {
    return 'normal'
  }
}

/** 写入场景，供 DEV 工具栏调用 */
export function setScenario(value) {
  // 生产构建下为空操作
  if (!import.meta.env.DEV) return
  if (!VALID.has(value)) return
  sessionStorage.setItem(STORAGE_KEY, value)
}
