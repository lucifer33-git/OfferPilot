/**
 * 「加入我们」团队申请（临时契约）
 * -------------------------------------------------
 * 后端已定稿为 `POST /api/v1/team/applications`（见 backend/docs/api/34-team.md），
 * 仍保留 `VITE_JOIN_US_APPLICATION_PATH` 覆盖能力，避免环境差异时改页面。
 * 真实路径只改本文件或环境变量，页面不感知。
 *
 * 请求体按后端 snake_case 约定组装；响应兼容 `id` / `application_id`
 * 与 `created_at` / `received_at`，缺字段时不编造回执编号。
 */
import { request } from './client'

const APPLICATION_PATH =
  import.meta.env.VITE_JOIN_US_APPLICATION_PATH || '/team/applications'

/** 页面表单（camelCase）→ 后端申请体（snake_case） */
function toPayload(form = {}) {
  const portfolio = String(form.portfolioUrl || '').trim()
  const note = String(form.note || '').trim()
  return {
    name: String(form.name || '').trim(),
    student_id_or_department: String(form.identity || '').trim(),
    roles: Array.isArray(form.roles) ? form.roles : [],
    skills_experience: String(form.skills || '').trim(),
    weekly_hours: String(form.weeklyHours || '').trim(),
    contact: String(form.contact || '').trim(),
    ...(portfolio ? { portfolio_url: portfolio } : {}),
    ...(note ? { extra_notes: note } : {}),
  }
}

/**
 * 提交团队申请。
 * @param {object} form 页面表单
 * @returns {Promise<{ id: string, receivedAt: string }>} 回执信息
 */
export async function submitJoinApplication(form) {
  const data = await request(APPLICATION_PATH, {
    method: 'POST',
    body: toPayload(form),
    // 申请本身不依赖登录态；失败只展示文案，不触发全局 401 跳转
    skipUnauthorized: true,
  })

  const receipt = data || {}
  return {
    id: String(receipt.id || receipt.application_id || '').trim(),
    receivedAt: String(receipt.created_at || receipt.received_at || '').trim(),
  }
}

/** 接口异常 → 表单可读原因（保留后端给出的具体字段提示） */
export function describeJoinApplicationError(error) {
  const mapped = {
    10001: '提交内容不符合要求，请检查标红的字段',
    10004: '提交过于频繁，请稍后再试',
    11001: '内容被判定为垃圾信息，请修改后重试',
    11002: '该联系方式已提交过申请，我们会在 3 个工作日内回复',
  }
  if (!error) return '提交失败，请稍后重试'
  return mapped[error.code] || error.message || '提交失败，请稍后重试'
}
