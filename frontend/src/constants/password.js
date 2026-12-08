/** 密码规则（注册与修改密码共用；后端 `validate_password_policy` 为准）。 */

export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_LENGTH = 64
export const PASSWORD_HINT = '8–64 位，同时包含字母和数字，且不能与手机号相同'

/**
 * 前端预校验：只做长度与字符类型；是否与手机号相同、是否命中弱密码
 * 由后端统一判定（避免前后端口径漂移）。
 */
export function isValidPassword(password) {
  const value = String(password || '')
  if (value.length < PASSWORD_MIN_LENGTH || value.length > PASSWORD_MAX_LENGTH) {
    return false
  }
  return /[A-Za-z]/.test(value) && /\d/.test(value)
}
