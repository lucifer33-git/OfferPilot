/**
 * 简历模板与异步生成任务接口
 * -------------------------------------------------
 * 契约（backend `app/routers/resumes.py` / `resume_templates.py`）：
 * - GET  /resume-templates → data.templates[]，preview_url 恒为 null；
 * - POST /resumes（202）需 Header `Idempotency-Key`（8–64 位），
 *   body `{ title?, target_job_id?, template_id? }`；
 * - GET  /resumes/{task_id} → data.task（QUEUED/PROCESSING/SUCCEEDED/FAILED/TIMEOUT）；
 * - GET  /resumes/{task_id}/files/{pdf|tex} → 文件流。
 */
import { downloadFile, request } from './client'

/** 模板列表：真实模式直连接口；mock 由 fetch 拦截返回同结构 */
export async function getResumeTemplates() {
  const data = await request('/resume-templates')
  return data?.templates || []
}

/** 幂等键：UUID 不可用时退化为时间戳 + 随机串（仍满足 8–64 位） */
function createIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `resume-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

/**
 * 创建生成任务（异步编译）。
 * 每次重试都生成新的幂等键，避免「同键不同参」的 409。
 */
export async function createResumeTask({ title, templateId, targetJobId }) {
  const body = { template_id: templateId }
  if (title) body.title = title
  if (targetJobId) body.target_job_id = targetJobId

  const data = await request('/resumes', {
    method: 'POST',
    body,
    headers: { 'Idempotency-Key': createIdempotencyKey() },
  })
  return data
}

/** 查询任务状态（轮询用） */
export async function getResumeTask(taskId) {
  const data = await request(`/resumes/${taskId}`)
  return data?.task || null
}

/** 下载产物：fileType = 'pdf' | 'tex' */
export async function downloadResumeFile(taskId, fileType) {
  return downloadFile(`/resumes/${taskId}/files/${fileType}`, `resume.${fileType}`)
}
