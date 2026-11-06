/**
 * 公测报名状态
 * -------------------------------------------------
 * 后端公开接口：`GET /api/v1/auth/registration-status`（无需登录），返回
 * `registration_open` / `seat_limit` / `registered_users` / `seats_remaining` / `invite_code_required`。
 * `seat_limit = 0` 表示不限量，此时 `seats_remaining` 为 null。
 *
 * 路径可用 `VITE_REGISTRATION_STATUS_PATH` 覆盖；关键字段缺失时归一化返回 null，
 * 页面回落到「实时剩余名额暂不可用」，不编造数字也不阻塞注册表单。
 */
import { request } from './client'

const STATUS_PATH =
  import.meta.env.VITE_REGISTRATION_STATUS_PATH || '/auth/registration-status'

/** 接口不可用时页面展示的名额上限（仅展示口径，不用于推算剩余） */
export const DEFAULT_SEAT_LIMIT = 1000

function toCount(value) {
  if (value == null || value === '') return null
  const num = Number(value)
  return Number.isInteger(num) && num >= 0 ? num : null
}

/** 归一化报名状态；`seat_limit` / `registered_users` 缺失返回 null */
export function normalizeRegistrationStatus(data) {
  const payload = data || {}
  const seatLimit = toCount(payload.seat_limit ?? payload.seatLimit)
  const registeredUsers = toCount(payload.registered_users ?? payload.registeredUsers)
  if (seatLimit == null || registeredUsers == null) return null

  const unlimited = seatLimit === 0
  const remainingRaw = payload.seats_remaining ?? payload.seatsRemaining
  const remaining = unlimited
    ? null
    : toCount(remainingRaw) ?? Math.max(seatLimit - registeredUsers, 0)

  return {
    registrationOpen: payload.registration_open ?? payload.registrationOpen ?? true,
    inviteCodeRequired: Boolean(payload.invite_code_required ?? payload.inviteCodeRequired),
    seatLimit,
    registeredUsers,
    seatsRemaining: remaining,
    unlimited,
  }
}

/** 拉取报名状态；失败由页面回落到占位说明，不让整页失败 */
export async function getRegistrationStatus() {
  const data = await request(STATUS_PATH, { skipUnauthorized: true })
  return normalizeRegistrationStatus(data)
}
