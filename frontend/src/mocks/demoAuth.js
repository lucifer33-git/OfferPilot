/**
 * DEV ONLY：演示账号定义与登录态构造
 * -------------------------------------------------
 * 该模块只允许通过 `import('@/mocks/demoAuth')` 在 `import.meta.env.DEV` 分支中加载。
 * production 构建里不应出现这里的手机号与密码；验证方式见 README「演示账号」小节。
 */
import { DEMO_TOKEN_PREFIX } from '@/composables/useAuth'

/** 演示账号：仅用于本地开发预览，不具备真实鉴权意义 */
export const DEMO_ACCOUNT = {
  phone: '13800000000',
  password: 'Demo@123456',
  nickname: '演示用户',
}

/** 判断输入是否命中演示账号 */
export function isDemoCredential(account, password) {
  return account.trim() === DEMO_ACCOUNT.phone && password === DEMO_ACCOUNT.password
}

/** 构造演示登录态：令牌带 demo. 前缀，生产环境会被拒绝 */
export function buildDemoSession() {
  return {
    token: `${DEMO_TOKEN_PREFIX}${Date.now().toString(36)}`,
    user: {
      id: 'demo-user',
      nickname: DEMO_ACCOUNT.nickname,
      phone: DEMO_ACCOUNT.phone,
      role: 'USER',
      avatarText: '演',
    },
  }
}
