/**
 * 岗位市场数据适配层
 * -------------------------------------------------
 * 后端 `GET /api/v1/dashboard` 的字段与仪表盘展示模型不同，统一在这里归一化，
 * 避免页面直接依赖接口细节。产品不展示单条岗位，因此不再保留岗位列表/详情映射。
 *
 * 口径要求：
 * - 样本来源必须来自 `market_meta`，不写死日期/数量；
 * - 薪资缺失（null）显示「来源未公开」，不估算、不补 0；
 * - `market_meta` 缺失时返回 null，由页面显示「数据来源待更新」。
 */

/** DEV 且未显式关闭 mock 时，走 fixtures；真实模式请求后端接口。 */
export function isMockMode() {
  return Boolean(import.meta.env.DEV) && import.meta.env.VITE_USE_MOCK !== 'false'
}

/** 后端来源标识 → 展示名；只保留契约内来源，未知 code 不直接展示。 */
const SOURCE_LABELS = {
  tencent_campus: '腾讯',
  jd_campus: '京东',
}

/** 数据集口径来源（`jobs` 是未导入聚合表时的回退来源） */
const DATASET_SOURCES = new Set(['tencent_campus', 'jd_campus'])

function formatDate(value) {
  if (typeof value !== 'string' || !value) return null
  return value.slice(0, 10)
}

function isFiniteNumber(value) {
  return typeof value === 'number' && Number.isFinite(value)
}

/**
 * 归一化采集元信息：样本量 / 统计日期 / 来源说明 / 口径提示
 * -------------------------------------------------
 * 硬要求：来源条文案完全由接口返回值渲染。
 * - 数据集态：`source=tencent_campus,jd_campus` 且带 `stat_date`；
 * - 回退态：`source="jobs"` 或无 `stat_date`（聚合表未导入），
 *   此时不展示样本量与日期，页面统一显示「数据待更新」。
 */
export function normalizeMarketMeta(meta) {
  if (!meta) return null

  const sampleSize = isFiniteNumber(meta.sample_size) ? meta.sample_size : null
  const collectedAt = formatDate(meta.collected_at)
  const statDate = formatDate(meta.stat_date)
  const sourceNote = typeof meta.source_note === 'string' ? meta.source_note : ''
  // v0.3.3 新增口径字段：维度清单 / 占比分母 / 可直接展示的说明文字
  const dimensions = Array.isArray(meta.dimensions)
    ? meta.dimensions
        .map((item) => String(item || '').trim().toLowerCase())
        .filter(Boolean)
    : []
  const denominator = isFiniteNumber(meta.denominator) ? meta.denominator : null
  // notes 由后端下发，原样透传，不改写
  const notes = typeof meta.notes === 'string' ? meta.notes : ''

  const rawSources = String(meta.source || '')
    .split(',')
    .map((item) => item.trim().toLowerCase())
    .filter(Boolean)

  const isFallback =
    rawSources.includes('jobs') || !statDate || !rawSources.some((item) => DATASET_SOURCES.has(item))

  if (isFallback) {
    // 聚合表未导入：不输出任何样本口径，避免让人误以为数据已就绪
    return {
      sampleSize,
      collectedAt,
      sourceNames: [],
      description: null,
      caveat: '',
      salaryNote: '',
      sourceNote,
      dimensions,
      denominator,
      notes,
      available: false,
      fallback: true,
    }
  }

  const sourceNames = [
    ...new Set(
      rawSources
        .map((item) => SOURCE_LABELS[item])
        .filter(Boolean),
    ),
  ]

  const description = sampleSize
    ? `样本来源：${sourceNames.length ? `${sourceNames.join('、')}公开岗位` : '公开岗位'}（${sampleSize} 条${statDate ? `，统计日期 ${statDate}` : ''}）`
    : null

  if (!description) {
    return {
      sampleSize,
      collectedAt,
      sourceNames,
      description: null,
      caveat: '',
      salaryNote: '',
      sourceNote,
      dimensions,
      denominator,
      notes,
      available: false,
      fallback: false,
    }
  }

  return {
    sampleSize,
    collectedAt,
    sourceNames,
    description,
    // 覆盖范围只由接口 source 生成，不写死公司名
    caveat: sourceNames.length
      ? `注意：样本仅覆盖${sourceNames.join('、')}两家公司的公开校招岗位，技术研发等高占比项是该样本的结构，不代表整个市场。`
      : '',
    salaryNote: '薪资：来源未公开（岗位来源未提供薪资字段，未做估算）。',
    sourceNote,
    dimensions,
    denominator,
    notes,
    available: true,
    fallback: false,
  }
}

/** 多维分布维度顺序：与后端 `market_meta.dimensions` 的小写键一致 */
const BREAKDOWN_DIMENSIONS = ['city', 'job_type', 'identity', 'education', 'major', 'skill']

function normalizeBreakdownItem(item) {
  return {
    key: String(item?.key ?? ''),
    jobCount: isFiniteNumber(item?.job_count) ? item.job_count : null,
    sampleSize: isFiniteNumber(item?.sample_size) ? item.sample_size : null,
    // ratio 直接读接口返回值，不按 job_count 反算（分母见 market_meta.denominator）
    ratio: isFiniteNumber(item?.ratio) ? item.ratio : null,
    // 数据集未公开薪资时为 null，页面展示「来源未公开」，不补 0
    salaryMin: isFiniteNumber(item?.avg_salary_min) ? item.avg_salary_min : null,
    salaryMax: isFiniteNumber(item?.avg_salary_max) ? item.avg_salary_max : null,
  }
}

/**
 * 归一化 `data.breakdowns`：只保留契约内的维度，空维度不占位，
 * 由页面结合 `market_meta.dimensions` 决定是否渲染模块。
 */
export function normalizeBreakdowns(breakdowns) {
  const result = {}
  if (!breakdowns) return result

  BREAKDOWN_DIMENSIONS.forEach((dimension) => {
    const list = breakdowns[dimension]
    if (!Array.isArray(list)) return
    const items = list.map(normalizeBreakdownItem).filter((item) => item.key)
    if (items.length) result[dimension] = items
  })

  return result
}

/** 归一化看板指标；缺失值保持 null，由页面显示「数据待更新 / 来源未公开」。 */
export function normalizeMetrics(metrics) {
  if (!metrics) return null
  return {
    publishedJobs: isFiniteNumber(metrics.published_jobs) ? metrics.published_jobs : null,
    cities: isFiniteNumber(metrics.cities) ? metrics.cities : null,
    skills: isFiniteNumber(metrics.skills) ? metrics.skills : null,
    averageSalary:
      isFiniteNumber(metrics.average_salary) && metrics.average_salary > 0
        ? metrics.average_salary
        : null,
    sampleSize: isFiniteNumber(metrics.sample_size) ? metrics.sample_size : null,
  }
}
