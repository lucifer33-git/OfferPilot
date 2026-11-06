/**
 * 公测信息（临时契约）
 * -------------------------------------------------
 * 后端公测配置接口尚未定稿，路径先集中在这里，默认 `GET /auth/public-beta`，
 * 可用 `VITE_PUBLIC_BETA_PATH` 覆盖；后续契约发布只需改本文件。
 *
 * 约定响应（兼容 snake_case / camelCase）：
 * {
 *   "invite_required": true,          // 后台是否要求邀请码
 *   "quota": { "total": 120, "used": 87, "remaining": 33 } | null
 * }
 * 名额字段也可能平铺为 quota_total / registered_count / remaining_quota。
 */
import { request } from './client'

const PUBLIC_BETA_PATH = import.meta.env.VITE_PUBLIC_BETA_PATH || '/auth/public-beta'

/** 本次公测名额上限（接口未返回时用于页面展示，不用于伪造剩余人数） */
export const DEFAULT_QUOTA_TOTAL = 1000

function toNumber(value) {
  const num = Number(value)
  return Number.isFinite(num) && num >= 0 ? num : null
}

/** 归一化名额：缺任一必要字段时返回 null，不编造数字 */
function normalizeQuota(data) {
  const quota = data?.quota || data || {}
  const total = toNumber(quota.total ?? quota.quota_total ?? quota.total_quota)
  const remaining = toNumber(quota.remaining ?? quota.remaining_quota ?? quota.quota_remaining)
  const usedRaw = toNumber(quota.used ?? quota.registered_count ?? quota.used_quota)
  const used = usedRaw ?? (total != null && remaining != null ? total - remaining : null)

  if (total == null && remaining == null) return null
  const normalizedTotal = total ?? (used != null && remaining != null ? used + remaining : null)
  if (normalizedTotal == null) return null
  const normalizedRemaining = remaining ?? Math.max(normalizedTotal - (used || 0), 0)
  return {
    total: normalizedTotal,
    used: used ?? Math.max(normalizedTotal - normalizedRemaining, 0),
    remaining: normalizedRemaining,
  }
}

export function normalizePublicBeta(data) {
  const payload = data || {}
  const quota = normalizeQuota(payload)
  return {
    inviteRequired: Boolean(payload.invite_required ?? payload.inviteRequired),
    quota,
    note: String(payload.note || '').trim(),
    channelOpen: payload.channel_open ?? payload.channelOpen ?? null,
  }
}

/** 拉取公测配置；失败由页面展示「名额信息暂不可用」，不让整页失败 */
export async function getPublicBetaInfo() {
  const data = await request(PUBLIC_BETA_PATH)
  return normalizePublicBeta(data)
}
