/**
 * 公测报名状态
 * -------------------------------------------------
 * 后端公开接口：`GET /api/v1/auth/registration-status`（无需登录），返回
 * `registration_open` / `seat_limit` / `registered_users` / `seats_remaining` / `invite_code_required`；
 * 多校版本追加 `schools[]`（每校独立名额），字段名兼容 snake_case / camelCase。
 * `seat_limit = 0` 表示不限量，此时 `seats_remaining` 为 null。
 *
 * 路径可用 `VITE_REGISTRATION_STATUS_PATH` 覆盖；关键字段缺失时归一化返回 null，
 * 页面回落到「实时剩余名额暂不可用」，不编造数字也不阻塞注册表单。
 */
import { identifySchool, schoolDisplayName } from '@/constants/schools'
import { request } from './client'
import { normalizeQuota } from './quota'

const STATUS_PATH =
  import.meta.env.VITE_REGISTRATION_STATUS_PATH || '/auth/registration-status'

/** 接口不可用时页面展示的名额上限（仅展示口径，不用于推算剩余） */
export const DEFAULT_SEAT_LIMIT = 1000

function normalizeSchoolEntry(item) {
  if (!item || typeof item !== 'object') return null
  const key = identifySchool(
    item.school_key ?? item.schoolKey ?? item.school_code ?? item.schoolCode ?? item.school_name,
  )
  const name = schoolDisplayName(key, item.school_name ?? item.schoolName ?? '')
  if (!key && !name) return null
  return {
    key,
    name,
    inviteCodePrefix: String(
      item.invite_code_prefix ?? item.inviteCodePrefix ?? '',
    ).trim(),
    ...normalizeQuota(item),
  }
}

/**
 * 按邀请码前缀解析学校（后端公开报名状态里下发 `invite_code_prefix`）。
 * 后端约定：无学校前缀的老码回退到 default_school_code（目前为 SUFE）；
 * 是否为有效邀请码仍以后端提交结果为准，前端只负责展示对应学校与本校名额。
 */
export function resolveInviteSchool(code, status) {
  const raw = String(code ?? '').trim().toLowerCase()
  if (!raw) return null
  const schools = Array.isArray(status?.schools) ? status.schools : []
  const matched = schools.find((school) => {
    const prefix = String(school.inviteCodePrefix || '').toLowerCase()
    return Boolean(prefix) && raw.startsWith(prefix)
  })
  if (matched) return { ...matched, viaDefault: false }

  const fallback = schools.find((school) => school.key === status?.defaultSchoolCode)
  return fallback ? { ...fallback, viaDefault: true } : null
}

/** 归一化报名状态；`seat_limit` / `registered_users` 缺失返回 null */
export function normalizeRegistrationStatus(data) {
  const payload = data || {}
  const quota = normalizeQuota(payload)
  if (quota.seatLimit == null || quota.registeredUsers == null) return null

  const schools = (Array.isArray(payload.schools) ? payload.schools : [])
    .map(normalizeSchoolEntry)
    .filter(Boolean)

  return {
    registrationOpen: payload.registration_open ?? payload.registrationOpen ?? true,
    inviteCodeRequired: Boolean(payload.invite_code_required ?? payload.inviteCodeRequired),
    seatLimit: quota.seatLimit,
    registeredUsers: quota.registeredUsers,
    seatsRemaining: quota.unlimited ? null : quota.seatsRemaining,
    unlimited: quota.unlimited,
    defaultSchoolCode: identifySchool(
      payload.default_school_code ?? payload.defaultSchoolCode ?? '',
    ),
    schools,
  }
}

/** 拉取报名状态；失败由页面回落到占位说明，不让整页失败 */
export async function getRegistrationStatus() {
  const data = await request(STATUS_PATH, { skipUnauthorized: true })
  return normalizeRegistrationStatus(data)
}
