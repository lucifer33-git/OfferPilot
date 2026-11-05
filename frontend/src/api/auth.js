/**
 * 登录接口
 * -------------------------------------------------
 * 返回结构与后端一致：{ code, message, data }。
 * 登录方式由环境变量控制：
 * - VITE_USE_MOCK=false：调用真实 POST /api/v1/auth/login；
 * - 开发模式且未显式关闭 mock（默认）：使用演示账号；
 * - 生产构建：始终走真实接口，演示分支与凭据不会进入产物。
 *
 * 生产安全保证：演示凭据只在 @/mocks/demoAuth 中，通过动态 import 加载，
 * 且被 import.meta.env.DEV 包住；生产包不会包含该模块。
 */
import { request } from './client'

/** mock 仅限开发模式；显式设置 VITE_USE_MOCK=false 时开发环境也切到真实接口 */
const USE_MOCK = import.meta.env.DEV && import.meta.env.VITE_USE_MOCK !== 'false'

const DEMO_DISABLED_MESSAGE = '登录接口待接入'

export async function loginWithPassword({ account, password }) {
  if (!USE_MOCK) {
    try {
      const data = await request('/auth/login', {
        method: 'POST',
        body: { account, password },
        // 登录失败（401）只提示，不触发全局 401 跳转，避免登录页自我重定向
        skipUnauthorized: true,
      })
      return { code: 0, message: '登录成功', data }
    } catch (error) {
      return {
        code: error.code || 40101,
        message: error.message || '登录失败，请稍后重试',
        data: null,
      }
    }
  }

  if (import.meta.env.DEV) {
    // 仅开发模式加载演示账号模块，避免凭据进入生产包
    const { isDemoCredential, buildDemoSession } = await import('@/mocks/demoAuth')

    if (isDemoCredential(account, password)) {
      return {
        code: 0,
        message: '演示登录成功',
        data: buildDemoSession(),
      }
    }
  }

  return {
    code: 40101,
    message: import.meta.env.DEV ? '账号或密码错误，请使用演示账号' : DEMO_DISABLED_MESSAGE,
    data: null,
  }
}
