/**
 * 名额归一化（邀请码查询 / 报名状态共用）
 * -------------------------------------------------
 * 后端字段名尚未定稿，这里同时接受 snake_case 与 camelCase，
 * 字段缺失时不做推算以外的编造：`seats_remaining` 缺失才用上限与已报名数相减。
 */
import { request } from './client'

export function toCount(value) {
  if (value == null || value === '') return null
  const num = Number(value)
  return Number.isInteger(num) && num >= 0 ? num : null
}

/**
 * @returns {{ seatLimit: number|null, registeredUsers: number|null,
 *   seatsRemaining: number|null, unlimited: boolean, full: boolean }}
 */
export function normalizeQuota(source = {}) {
  const seatLimit = toCount(source.seat_limit ?? source.seatLimit ?? source.limit)
  const registeredUsers = toCount(
    source.registered_users ?? source.registeredUsers ?? source.registered,
  )
  const unlimited = seatLimit === 0

  let seatsRemaining = null
  if (!unlimited) {
    const declared = toCount(source.seats_remaining ?? source.seatsRemaining ?? source.remaining)
    if (declared != null) seatsRemaining = declared
    else if (seatLimit != null && registeredUsers != null) {
      seatsRemaining = Math.max(seatLimit - registeredUsers, 0)
    }
  }

  return {
    seatLimit,
    registeredUsers,
    seatsRemaining,
    unlimited,
    full: unlimited ? false : seatsRemaining === 0,
  }
}

/**
 * 每日签到领额度
 * -------------------------------------------------
 * `POST /api/v1/users/me/quota/check-in`，无请求体、需登录。
 * - 北京时间自然日，一天一次；
 * - `granted = min(3, 20 - 现有额度)`；
 * - 免费窗口内 `409 / 30015`，不限额度账号 `409 / 30016`。
 */
export async function checkInQuota() {
  const data = await request('/users/me/quota/check-in', { method: 'POST' })
  return normalizeCheckIn(data?.check_in ?? data)
}

export function normalizeCheckIn(source = {}) {
  const flag = (snake, camel) => Boolean(source[snake] ?? source[camel])
  return {
    checkInId: source.check_in_id ?? source.checkInId ?? '',
    checkInDate: source.check_in_date ?? source.checkInDate ?? '',
    alreadyCheckedIn: flag('already_checked_in', 'alreadyCheckedIn'),
    granted: toCount(source.granted) ?? 0,
    quotaBefore: toCount(source.quota_before ?? source.quotaBefore),
    quotaRemaining: toCount(source.quota_remaining ?? source.quotaRemaining),
    quotaCap: toCount(source.quota_cap ?? source.quotaCap),
    capped: flag('capped', 'capped'),
  }
}

/** 签到错误码 → 明确文案；30015 / 30016 是账号状态，不按普通失败处理 */
export function describeCheckInError(error) {
  if (error?.code === 30015) return '免费期内无需签到，额度照常可用'
  if (error?.code === 30016) return '该账号不限额度，无需签到'
  if (error?.code === 20001 || error?.code === 40101) return '登录状态已失效，请重新登录'
  if (error?.code === 20006) return '账号已被禁用，无法签到'
  return error?.message || '网络异常，签到失败，请重试'
}
