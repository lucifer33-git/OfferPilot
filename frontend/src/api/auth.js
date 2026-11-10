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
import { getRefreshToken } from '@/composables/useAuth'

/** mock 仅限开发模式；显式设置 VITE_USE_MOCK=false 时开发环境也切到真实接口 */
const USE_MOCK = import.meta.env.DEV && import.meta.env.VITE_USE_MOCK !== 'false'

const DEMO_DISABLED_MESSAGE = '登录接口待接入'

export async function loginWithPassword({ account, password }) {
  if (!USE_MOCK) {
    try {
      // 后端 LoginRequest 要求 phone / student_id 二选一（StrictModel 拒绝未知字段）。
      // 学号注册用户没有手机号，必须按学号提交，否则登不进去。
      // TODO(auth): 邮箱登录待后端扩展契约后再接。
      const identity = account.trim()
      // 三校学号均为 10 位数字（上财/北邮 20xx+6 位，武汉理工 10+2 位年份+6 位）；
      // 手机号恒为 11 位，因此按长度即可区分，不依赖某一所学校的学号前缀。
      const body = /^\d{10}$/.test(identity)
        ? { student_id: identity, password }
        : { phone: identity, password }
      const payload = await request('/auth/login', {
        method: 'POST',
        body,
        // 登录失败（401）只提示，不触发全局 401 跳转，避免登录页自我重定向
        skipUnauthorized: true,
      })
      // 真实响应为 { user, tokens: { access_token, ... } }，统一成页面使用的 { token, user }
      const token = payload?.tokens?.access_token || payload?.token
      if (!token) {
        return { code: 40101, message: '登录响应缺少访问令牌，请检查接口契约', data: null }
      }
      return {
        code: 0,
        message: '登录成功',
        data: {
          token,
          refreshToken: payload?.tokens?.refresh_token || '',
          expiresIn: payload?.tokens?.expires_in || 0,
          user: payload.user,
        },
      }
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

/**
 * 公测学号直注（绕过短信服务商）。
 * 后端 `POST /auth/register` 201 直接返回 { user, tokens }，前端据此自动登录；
 * mock 模式下由 `mocks/index.js` 的同路径拦截返回同结构，保证演示链路可跑。
 * 失败时保留错误码，由页面按码映射可读文案（不统一「注册失败」）。
 */
export async function registerWithStudentId({ studentId, password, nickname, inviteCode }) {
  try {
    const identity = studentId.trim()
    const invite = String(inviteCode || '').trim()
    const payload = await request('/auth/register', {
      method: 'POST',
      body: {
        method: 'student_id',
        student_id: identity,
        password,
        ...(nickname?.trim() ? { nickname: nickname.trim() } : {}),
        // 邀请码仅在后台要求且用户填写时提交，避免给未上线该字段的后端传未知字段
        ...(invite ? { invite_code: invite } : {}),
        // 后端 RegisterRequest 必填且须为 true；页面已要求用户勾选同意
        agree_terms: true,
      },
      // 注册失败（409/422/403）只展示文案，不触发全局 401 跳转
      skipUnauthorized: true,
    })

    const token = payload?.tokens?.access_token || payload?.token
    if (!token) {
      return { code: 40001, message: '注册成功但未返回访问令牌，请直接登录', data: null }
    }
    return {
      code: 0,
      message: '注册成功',
      data: {
        token,
        refreshToken: payload?.tokens?.refresh_token || '',
        expiresIn: payload?.tokens?.expires_in || 0,
        user: payload.user,
      },
    }
  } catch (error) {
    return {
      code: error.code || 0,
      message: error.message || '注册失败，请稍后重试',
      data: null,
    }
  }
}

/**
 * 退出登录：吊销服务端刷新令牌。
 * 本地没有刷新令牌或接口失败时静默跳过，不影响前端清理登录态。
 * 支持由调用方先取出令牌再清理本地态，避免「先清 token 导致无法吊销」。
 */
export async function logoutWithServer(refreshToken = getRefreshToken()) {
  if (!refreshToken) return
  try {
    await request('/auth/logout', {
      method: 'POST',
      body: { refresh_token: refreshToken },
      skipUnauthorized: true,
    })
  } catch {
    // 令牌已过期或网络异常：服务端会话无意义，忽略错误继续本地退出
  }
}
