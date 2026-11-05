/**
 * 岗位市场数据适配层
 * -------------------------------------------------
 * 后端 `GET /api/v1/dashboard` 与 `GET /api/v1/jobs` 的字段与页面展示模型不同，
 * 统一在这里归一化，避免页面直接依赖接口细节。
 *
 * 口径要求：
 * - 样本来源必须来自 `market_meta`，不写死日期/数量；
 * - 薪资缺失（null）显示「来源未公开」，不估算、不补 0；
 * - `market_meta` 缺失时返回 null，由页面显示「数据来源待更新」。
 */

/** DEV 且未显式关闭 mock 时，走 fixtures；真实模式走 /jobs。 */
export function isMockMode() {
  return Boolean(import.meta.env.DEV) && import.meta.env.VITE_USE_MOCK !== 'false'
}

/** 后端来源标识 → 展示名；未知标识原样展示，不猜公司。 */
const SOURCE_LABELS = {
  tencent: '腾讯',
  tencent_campus: '腾讯',
  jd: '京东',
  jd_campus: '京东',
}

function formatDate(value) {
  if (typeof value !== 'string' || !value) return null
  return value.slice(0, 10)
}

function isFiniteNumber(value) {
  return typeof value === 'number' && Number.isFinite(value)
}

/** 归一化采集元信息：样本量 / 采集日期 / 来源说明 / 口径提示 */
export function normalizeMarketMeta(meta) {
  if (!meta) return null

  const sampleSize = isFiniteNumber(meta.sample_size) ? meta.sample_size : null
  const collectedAt = formatDate(meta.collected_at)
  const rawSources = String(meta.source || '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
  const sourceNames = [
    ...new Set(
      rawSources.map((item) => SOURCE_LABELS[item] || SOURCE_LABELS[item.toLowerCase()] || item),
    ),
  ].sort((a, b) => {
    // 固定展示顺序为「腾讯、京东」，与对外口径文案一致
    const order = ['腾讯', '京东']
    const ai = order.indexOf(a)
    const bi = order.indexOf(b)
    return (ai === -1 ? order.length : ai) - (bi === -1 ? order.length : bi)
  })

  const description = sampleSize
    ? `样本来源：${sourceNames.length ? `${sourceNames.join('、')}公开岗位` : '公开岗位'}（${sampleSize} 条${collectedAt ? `，截至 ${collectedAt}` : ''}）`
    : null

  if (!description) {
    return {
      sampleSize,
      collectedAt,
      sourceNames,
      description: null,
      caveat: '',
      salaryNote: '',
      available: false,
    }
  }

  const covered = sourceNames.length ? sourceNames.join('、') : '腾讯、京东'
  return {
    sampleSize,
    collectedAt,
    sourceNames,
    description,
    caveat: `注意：样本仅覆盖${covered}两家公司的公开校招岗位，技术研发等高占比项是该样本的结构，不代表整个市场。`,
    salaryNote: '薪资：来源未公开（岗位来源未提供薪资字段，未做估算）。',
    available: true,
  }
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

/** 真实岗位 → 看板记录视图模型 */
export function normalizeJob(job = {}) {
  // 后端 salary_min/salary_max 为必填整数；数据源未公开薪资时多为 0，
  // 因此 <=0 一律按「来源未公开」处理，不展示 0–0 元/月。
  const hasSalary =
    isFiniteNumber(job.salary_min) &&
    isFiniteNumber(job.salary_max) &&
    job.salary_min > 0 &&
    job.salary_max > 0
  const skills = Array.isArray(job.skills) ? job.skills : []
  return {
    id: job.id,
    category: '岗位',
    title: job.title || '未命名岗位',
    company: job.company_name || '',
    location: job.city || '未标注',
    salary: hasSalary ? `${job.salary_min}–${job.salary_max} 元/月` : '来源未公开',
    tags: skills
      .map((skill) => skill?.name)
      .filter(Boolean)
      .slice(0, 3),
    summary: job.description || job.requirements || '岗位描述待补充',
    updatedAt: formatDate(job.published_at || job.updated_at),
    heat: null,
  }
}
