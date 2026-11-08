/**
 * 名额归一化（邀请码查询 / 报名状态共用）
 * -------------------------------------------------
 * 后端字段名尚未定稿，这里同时接受 snake_case 与 camelCase，
 * 字段缺失时不做推算以外的编造：`seats_remaining` 缺失才用上限与已报名数相减。
 */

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
