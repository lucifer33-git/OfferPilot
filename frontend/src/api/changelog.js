/**
 * 更新日志接口适配层
 * -------------------------------------------------
 * 契约：`GET /api/v1/changelog`（公开接口，无需登录）
 * 返回 `{ latest_version, items: [{ version, title, released_at, entries: [{ type, text }] }] }`，
 * items 由后端按发布时间倒序返回。
 *
 * 前端只用 `latest_version` 判断是否需要弹窗，展示与它匹配的那一条版本；
 * 版本号与条目内容全部来自接口，不在前端写死。
 */
import { request } from './client'

/** 已读版本号的本地存储键；只在用户确认后写入 */
export const CHANGELOG_READ_KEY = 'offerpilot_changelog_read_version'

/** 条目类型 → 展示标签；未知类型保留原文，避免丢失后端信息 */
export const CHANGELOG_TYPE_LABELS = Object.freeze({
  feature: '新功能',
  fix: '修复',
  improvement: '优化',
})

/** 归一化单条更新条目 */
export function normalizeChangeEntry(entry) {
  if (!entry || typeof entry !== 'object') return null
  const text = String(entry.text ?? '').trim()
  if (!text) return null
  const rawType = String(entry.type ?? '').trim()
  const typeKey = rawType.toLowerCase()
  // 已知三态用于标签配色；未知类型归入 other，但文案仍使用后端原值
  const type = CHANGELOG_TYPE_LABELS[typeKey] ? typeKey : 'other'
  return {
    type,
    typeLabel: CHANGELOG_TYPE_LABELS[typeKey] || rawType || '更新',
    text,
  }
}

/** 归一化单个版本；缺少版本号视为无效数据 */
export function normalizeRelease(release) {
  if (!release || typeof release !== 'object') return null
  const version = String(release.version ?? '').trim()
  if (!version) return null
  return {
    version,
    title: String(release.title ?? '').trim(),
    releasedAt: String(release.released_at ?? release.releasedAt ?? '').trim(),
    entries: (Array.isArray(release.entries) ? release.entries : [])
      .map(normalizeChangeEntry)
      .filter(Boolean),
  }
}

/**
 * 归一化接口响应。
 * `latest` 优先匹配 latest_version，缺失时退回接口返回的第一条（后端已倒序）。
 */
export function normalizeChangelog(data) {
  const items = (Array.isArray(data?.items) ? data.items : []).map(normalizeRelease).filter(Boolean)
  const latestVersion = String(data?.latest_version ?? data?.latestVersion ?? '').trim()
  const latest = items.find((item) => item.version === latestVersion) || items[0] || null
  return {
    latestVersion: latestVersion || latest?.version || '',
    items,
    latest,
  }
}

/** 读取本地已读版本号 */
export function getReadChangelogVersion() {
  try {
    return localStorage.getItem(CHANGELOG_READ_KEY) || ''
  } catch {
    return ''
  }
}

/** 写入已读版本号：空值不写入，避免污染判断 */
export function markChangelogVersionRead(version) {
  const text = String(version || '').trim()
  if (!text) return
  try {
    localStorage.setItem(CHANGELOG_READ_KEY, text)
  } catch {
    // 隐私模式等禁用存储的场景：忽略，下次打开最多再弹一次
  }
}

/** 版本是否未读：没有版本号时不弹窗 */
export function shouldShowChangelog(latestVersion) {
  const version = String(latestVersion || '').trim()
  if (!version) return false
  return version !== getReadChangelogVersion()
}

/** 发布日期展示：解析失败时原样展示后端字符串，不编造日期 */
export function formatReleaseDate(value) {
  const text = String(value || '').trim()
  if (!text) return ''
  const date = new Date(text)
  if (Number.isNaN(date.getTime())) return text
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  }).format(date)
}

/** 拉取更新日志；失败由调用方静默忽略 */
export async function fetchChangelog() {
  const data = await request('/changelog', { skipUnauthorized: true })
  return normalizeChangelog(data)
}
