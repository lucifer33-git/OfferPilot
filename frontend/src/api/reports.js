/**
 * 求职报告接口
 * -------------------------------------------------
 * 契约（backend `app/routers/reports.py` / `app/services/report.py`）：
 * - POST /reports（202）需 Header `Idempotency-Key`（8–64 位），
 *   body `{ target_job_id? | target_job_title?, focus?[] }`；
 * - GET  /reports → data.items[]（摘要不含正文与公司名）；
 * - GET  /reports/{id} → data.report（含 content）；
 * - DELETE /reports/{id} → 204。
 * mock 模式继续读 `/job-reports` 样本，保持演示链路可用。
 */
import { request } from './client'
import { isMockMode } from './market'
import { formatDate } from '@/utils/datetime'

const STATUS_LABELS = {
  QUEUED: '排队中',
  PROCESSING: '生成中',
  SUCCEEDED: '已完成',
  FAILED: '失败',
  TIMEOUT: '超时',
}

const LEVEL_LABELS = {
  BEGINNER: '了解',
  INTERMEDIATE: '掌握',
  ADVANCED: '熟练',
}

const PRIORITY_LABELS = { HIGH: '高', MEDIUM: '中', LOW: '低' }

const FOCUS_LABELS = {
  SKILL_GAP: '技能差距',
  SALARY: '薪资',
  INTERVIEW: '面试',
  LEARNING: '学习',
  CITY: '城市',
}

export const REPORT_FOCUS_OPTIONS = Object.entries(FOCUS_LABELS).map(([value, label]) => ({
  value,
  label,
}))

function createIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `report-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

function statusLabel(status) {
  return STATUS_LABELS[status] || status || '未知状态'
}

function normalizeSummary(item) {
  return {
    id: item.id,
    jobTitle: item.target_job_title || '未指定目标岗位',
    // 列表摘要不返回公司名，不编造；为空时页面不渲染分隔符
    company: '',
    createdAt: formatDate(item.created_at),
    // 摘要不含正文，列表不展示 summary 行
    summary: '',
    score: item.match_score ?? '—',
    status: statusLabel(item.status),
    rawStatus: item.status,
  }
}

function buildSections(report) {
  const content = report.content || {}
  const sections = []

  if (content.summary) sections.push({ title: '综合结论', content: content.summary })

  const dimensions = content.dimensions || []
  if (dimensions.length) {
    sections.push({
      title: '分维度评分',
      content: dimensions
        .map((item) => `${item.name}：${item.score} 分 — ${item.comment || '暂无点评'}`)
        .join('\n'),
    })
  }

  const gaps = content.skill_gaps || []
  if (gaps.length) {
    sections.push({
      title: '技能差距',
      content: gaps
        .map(
          (item) =>
            `${item.skill_name}：目标${LEVEL_LABELS[item.required_level] || item.required_level}，` +
            `当前${item.user_level ? LEVEL_LABELS[item.user_level] || item.user_level : '未填写'}` +
            `（优先级${PRIORITY_LABELS[item.priority] || item.priority || '中'}）`,
        )
        .join('\n'),
    })
  }

  const jobs = content.recommended_jobs || []
  if (jobs.length) {
    sections.push({
      title: '推荐岗位',
      content: jobs
        .map(
          (item) =>
            `${item.title} · ${item.company_name || '公司未公开'} · ${item.city || '城市未公开'}` +
            `${item.match_reason ? ` — ${item.match_reason}` : ''}`,
        )
        .join('\n'),
    })
  }

  const plan = content.action_plan || []
  if (plan.length) {
    sections.push({
      title: '行动建议',
      content: plan
        .map((phase) => `${phase.phase}：${(phase.actions || []).join('；')}`)
        .join('\n'),
    })
  }

  const salary = content.salary_insight
  if (salary) {
    sections.push({
      title: '薪资参考',
      content:
        salary.sample_size > 0
          ? `${salary.city}：${salary.min}–${salary.max}，中位 ${salary.p50}（样本 ${salary.sample_size} 条）`
          : `${salary.city}：暂无公开薪资样本（接口未返回样本量）`,
    })
  }

  const risks = content.risk_notes || []
  if (risks.length) sections.push({ title: '风险提示', content: risks.join('\n') })

  const generator = report.generator || {}
  if (generator.source) {
    sections.push({
      title: '生成信息',
      content:
        `生成方式：${generator.source}` +
        (generator.degraded ? `（已降级：${generator.degrade_reason || '原因未提供'}）` : ''),
    })
  }

  return sections
}

function normalizeDetail(report) {
  const content = report.content || {}
  const keywords = [
    ...(content.dimensions || []).map((item) => item.name),
    ...(content.skill_gaps || []).map((item) => item.skill_name),
  ].filter(Boolean)
  return {
    id: report.id,
    jobTitle: report.target_job_title || '未指定目标岗位',
    company: '',
    createdAt: formatDate(report.created_at),
    status: statusLabel(report.status),
    score: report.match_score ?? '—',
    keywords: keywords.slice(0, 8),
    sections: buildSections(report),
    error: report.error || '',
    rawStatus: report.status,
  }
}

/** 报告列表（mock 模式沿用 fixtures，真实模式走 /reports） */
export async function getReports({ page = 1, pageSize = 6 } = {}) {
  if (isMockMode()) return request('/job-reports', { params: { page, pageSize } })

  const data = await request('/reports', { params: { page, page_size: pageSize } })
  return {
    list: (data?.items || []).map(normalizeSummary),
    total: data?.total || 0,
  }
}

/** 报告详情：真实模式把 content 映射为“概览 + 分节”，不补造字段 */
export async function getReportDetail(id) {
  if (isMockMode()) return request(`/job-reports/${id}`)
  const data = await request(`/reports/${id}`)
  return normalizeDetail(data?.report || {})
}

/** 生成任务队列：真实模式取最近报告，按状态展示（无进度字段，页面不渲染 100%） */
export async function getReportTasks({ page = 1, pageSize = 10 } = {}) {
  if (isMockMode()) return request('/job-reports/tasks', { params: { page, pageSize } })

  const data = await request('/reports', { params: { page, page_size: pageSize } })
  return {
    list: (data?.items || []).map((item) => ({
      id: item.id,
      name: item.target_job_title || '未指定目标岗位',
      createdAt: formatDate(item.created_at),
      status: statusLabel(item.status),
      progress: item.status === 'SUCCEEDED' ? 100 : null,
    })),
    total: data?.total || 0,
  }
}

/**
 * 创建报告（202）：返回 task_id / report_id 供轮询；mock 模式没有创建能力，
 * 明确抛错而不是伪造任务。
 */
export async function createReport(payload) {
  if (isMockMode()) throw new Error('mock 模式未提供报告创建接口，请切换真实模式')
  return request('/reports', {
    method: 'POST',
    body: payload,
    headers: { 'Idempotency-Key': createIdempotencyKey() },
  })
}

/** 可读错误文案（后端错误码 50001 报告不存在 / 50004 生成失败等） */
export function describeReportError(error) {
  if (error?.code === 50001) return '报告不存在或已删除'
  if (error?.code === 50004) return '报告生成失败，请稍后重试'
  if (error?.code === 10004) return '操作过于频繁，请稍后再试'
  return error?.message || '报告操作失败，请稍后重试'
}
