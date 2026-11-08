/**
 * 注册校验常量（前端唯一来源）
 * -------------------------------------------------
 * 学号规则：4 位年份 + 6 位编号，共 10 位（如 2025111191）。
 * - VITE_STUDENT_ID_PATTERN 可覆盖；
 * - 缺省值与后端 `app/core/config.py` 的 student_id_pattern 默认值保持一致（年份 2018–2035）。
 * 密码与昵称长度对齐后端 `RegisterRequest`（8–64 / 2–20）。
 */
const DEFAULT_STUDENT_ID_PATTERN = '^20(?:1[8-9]|2[0-9]|3[0-5])[0-9]{6}$'

export const STUDENT_ID_PATTERN =
  import.meta.env.VITE_STUDENT_ID_PATTERN || DEFAULT_STUDENT_ID_PATTERN

/** 全局复用同一个正则（无 g 标志，test 不依赖 lastIndex） */
export const STUDENT_ID_REGEX = new RegExp(STUDENT_ID_PATTERN)

export const STUDENT_ID_LENGTH = 10

export const STUDENT_ID_HINT = '学号格式不正确：应为 4 位年份 + 6 位编号，共 10 位（如 2025111191）'

export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_LENGTH = 64
export const NICKNAME_MIN_LENGTH = 2
export const NICKNAME_MAX_LENGTH = 20

/** 后端密码策略：长度 + 字母 + 数字，且不能与学号相同 */
export const PASSWORD_HINT = '密码需 8–64 位，且同时包含字母和数字'

export function isValidPassword(password, studentId = '') {
  if (typeof password !== 'string') return false
  if (password.length < PASSWORD_MIN_LENGTH || password.length > PASSWORD_MAX_LENGTH) return false
  if (password === studentId) return false
  return /[A-Za-z]/.test(password) && /\d/.test(password)
}

/**
 * 注册错误码 → 可读文案（逐类区分，不统一「注册失败」）。
 * 30008 同时覆盖「学号已注册」与「不在本次公测名单」：
 * 后端刻意同码同文案防枚举，前端合并展示（见 docs/api/10-auth.md）。
 *
 * 邀请码三档失败必须分开：无效 / 已停用 / 本校名额已满。
 * 30013、30014 为前端预留码位，等后端定稿后按实际码值替换；
 * 定稿前若后端仍复用旧码，describeRegisterError 会按 message 关键字拆分。
 */
export const REGISTER_ERROR_MESSAGES = {
  30004: '密码不符合安全策略：需 8–64 位，且同时包含字母和数字',
  30006: '学号注册通道未开放，请联系管理员或改用其他方式',
  30007: '学号格式不正确，请核对后重新填写',
  30008: '该学号已注册或不在本次公测名单，请核对后直接登录',
  30009: '学号注册通道暂不可用，请稍后重试',
  30010: '公测注册暂未开放，请留意后续通知',
  30011: '本轮公测名额已满，请留意后续开放通知',
  30012: '邀请码无效，请核对后重新填写',
  30013: '邀请码已停用，请联系发放人获取新的邀请码',
  30014: '本校名额已满，请留意后续开放通知',
  10004: '操作过于频繁，请稍后再试',
  10001: '提交的信息格式不正确，请检查学号、密码与昵称',
}

/** 邀请码失败文案（与名额区分，避免「名额已满」混用） */
export const INVITE_INVALID_MESSAGE = REGISTER_ERROR_MESSAGES[30012]
export const INVITE_DISABLED_MESSAGE = REGISTER_ERROR_MESSAGES[30013]
export const SCHOOL_SEATS_FULL_MESSAGE = REGISTER_ERROR_MESSAGES[30014]

/** 把接口异常/业务码转换成注册页可读文案 */
export function describeRegisterError(error) {
  if (!error) return '注册失败，请稍后重试'

  // 后端暂时复用邀请码错误码时，按 message 把三种情况拆开
  const text = String(error.message || '')
  if (/本校|学校.{0,6}名额/i.test(text) && /满|full/i.test(text)) {
    return SCHOOL_SEATS_FULL_MESSAGE
  }
  if (/邀请码|invite/i.test(text) && /停用|禁用|disabled|revoked/i.test(text)) {
    return INVITE_DISABLED_MESSAGE
  }

  const mapped = REGISTER_ERROR_MESSAGES[error.code]
  if (mapped) return mapped
  return error.message || '注册失败，请稍后重试'
}
