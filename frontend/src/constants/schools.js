/**
 * 学校目录（前端唯一来源）
 * -------------------------------------------------
 * 学校由邀请码决定，前端不用学号反推学校（上财与北邮学号规则相同，无法区分）。
 * 学号规则只用于输入体验的即时提示，最终一定以后端校验为准。
 */

/** 年份范围与后端 `student_id_pattern` 默认值保持一致（2018–2035） */
const YEAR_RANGE = '(?:1[8-9]|2[0-9]|3[0-5])'

export const SCHOOLS = Object.freeze({
  SUFE: {
    key: 'SUFE',
    name: '上海财经大学',
    shortName: '上财',
    studentId: {
      length: 10,
      pattern: `^20${YEAR_RANGE}[0-9]{6}$`,
      ruleText: '4 位年份 + 6 位编号，共 10 位',
      example: '2025111191',
    },
  },
  BUPT: {
    key: 'BUPT',
    name: '北京邮电大学',
    shortName: '北邮',
    studentId: {
      length: 10,
      pattern: `^20${YEAR_RANGE}[0-9]{6}$`,
      ruleText: '4 位年份 + 6 位编号，共 10 位',
      example: '2025118888',
    },
  },
  WHUT: {
    key: 'WHUT',
    name: '武汉理工大学',
    shortName: '武汉理工',
    studentId: {
      length: 10,
      pattern: `^10${YEAR_RANGE}[0-9]{6}$`,
      ruleText: '10 + 两位年份 + 6 位编号，共 10 位',
      example: '1024123456',
    },
  },
})

export const SCHOOL_OPTIONS = Object.freeze(
  Object.values(SCHOOLS).map((school) => ({ value: school.key, label: school.name })),
)

/** 未识别学校时的通用规则（仅体验兜底，不用于判断学校） */
const GENERIC_STUDENT_ID_RULE = {
  length: 10,
  pattern: `^20${YEAR_RANGE}[0-9]{6}$`,
  ruleText: '4 位年份 + 6 位编号，共 10 位',
  example: '2025111191',
}

function normalizeKey(value) {
  return String(value ?? '').trim().toUpperCase()
}

/** 按学校 key 取配置；未知返回 null */
export function getSchool(key) {
  return SCHOOLS[normalizeKey(key)] || null
}

/** 按学校名 / 简称 / key 反查学校 key（接口字段不稳定时兜底） */
export function identifySchool(value) {
  const raw = String(value ?? '').trim()
  if (!raw) return ''
  const byKey = SCHOOLS[normalizeKey(raw)]
  if (byKey) return byKey.key
  const lowered = raw.toLowerCase()
  const matched = Object.values(SCHOOLS).find(
    (school) =>
      school.name === raw ||
      school.shortName === raw ||
      school.name.toLowerCase() === lowered,
  )
  return matched?.key || ''
}

/** 取学号规则；学校未识别时返回通用规则 */
export function getStudentIdRule(schoolKey) {
  const school = getSchool(schoolKey)
  const rule = school?.studentId || GENERIC_STUDENT_ID_RULE
  return {
    ...rule,
    regex: new RegExp(rule.pattern),
  }
}

/**
 * 学号即时校验（仅体验层）。
 * 学校未识别时只校验位数，不用某一所学校的格式误报（最终以后端校验为准）。
 * @returns {{ state: 'empty'|'digits'|'incomplete'|'invalid'|'valid', message: string }}
 */
export function validateStudentId(schoolKey, value) {
  const raw = String(value ?? '').trim()
  if (!raw) return { state: 'empty', message: '' }

  const rule = getStudentIdRule(schoolKey)
  if (/[^\d]/.test(raw)) {
    return { state: 'digits', message: '学号只能包含数字' }
  }
  if (raw.length < rule.length) {
    return { state: 'incomplete', message: `还差 ${rule.length - raw.length} 位数字` }
  }
  // 学校由邀请码决定；未识别时不做格式断言，避免拿上财规则误判武汉理工
  if (!getSchool(schoolKey)) return { state: 'valid', message: '' }
  if (!rule.regex.test(raw)) {
    return {
      state: 'invalid',
      message: `学号格式不正确：${rule.ruleText}（如 ${rule.example}）`,
    }
  }
  return { state: 'valid', message: '' }
}

/** 学校名（用于名额展示）；未知学校回退传入值 */
export function schoolDisplayName(schoolKey, fallback = '') {
  return getSchool(schoolKey)?.name || String(fallback || '').trim()
}
