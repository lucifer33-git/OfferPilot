/**
 * 技术前沿动态（`GET /api/v1/dashboard/tech-frontier`）
 * -------------------------------------------------
 * 契约见 `backend/docs/api/30-tech-frontier.md`：
 * - 接口刻意不返回仓库 URL，前端也不做外链跳转；
 * - `refreshed_at=null` / `source=none` 表示数据未导入，页面显示「数据待更新」；
 * - `source_note` 原样展示，不改写口径。
 */
import { request } from './client'

const DEFAULT_PAGE_SIZE = 6

export async function getTechFrontier({ page = 1, pageSize = DEFAULT_PAGE_SIZE, topN = 10 } = {}) {
  const data = await request('/dashboard/tech-frontier', {
    params: { page, page_size: pageSize, top_n: topN },
  })

  return {
    refreshedAt: data?.refreshed_at ?? null,
    windowDays: data?.window_days ?? 30,
    newReposSince: data?.new_repos_since ?? null,
    source: data?.source || 'none',
    sourceNote: data?.source_note || '',
    sampleSize: data?.sample_size ?? 0,
    topN: data?.top_n ?? topN,
    languages: normalizeAggregate(data?.aggregates?.languages),
    topics: normalizeAggregate(data?.aggregates?.topics),
    newRepos30d: data?.aggregates?.new_repos_30d ?? 0,
    items: Array.isArray(data?.items)
      ? data.items.map((item) => ({
          repoName: item.repo_name || '',
          language: item.language ?? null,
          stars: item.stars ?? 0,
          description: item.description ?? null,
        }))
      : [],
    page: data?.page ?? page,
    pageSize: data?.page_size ?? pageSize,
    total: data?.total ?? 0,
    hasNext: Boolean(data?.has_next),
  }
}

function normalizeAggregate(list) {
  if (!Array.isArray(list)) return []
  return list.map((item) => ({
    name: item.name || '未标注',
    repoCount: item.repo_count ?? 0,
    ratio: typeof item.ratio === 'number' ? item.ratio : null,
  }))
}

/** 没有快照即空态：不编造条目，也不把 0 当成有效数据 */
export function isEmptyFrontier(data) {
  return !data || data.source === 'none' || data.refreshedAt === null
}
