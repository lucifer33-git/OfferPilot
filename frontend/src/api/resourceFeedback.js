/**
 * 学习资源需求反馈（适配层）
 * -------------------------------------------------
 * 后端接口路径尚未最终确定，默认提交到 /learning/resource-requests；
 * 部署时可用 VITE_RESOURCE_FEEDBACK_PATH 覆盖，前端不写死路径。
 * 约定字段：target_job_title / note / plan_id，返回 request id 与状态。
 */
import { request } from '@/api/client'

const DEFAULT_PATH = '/learning/resource-requests'

export function getResourceFeedbackPath() {
  return import.meta.env.VITE_RESOURCE_FEEDBACK_PATH || DEFAULT_PATH
}

export async function submitResourceRequest({ targetTitle, note = '', planId = '' }) {
  const data = await request(getResourceFeedbackPath(), {
    method: 'POST',
    body: {
      target_job_title: String(targetTitle || '').trim(),
      note: String(note || '').trim(),
      plan_id: planId || undefined,
    },
  })
  const id = data?.id ?? data?.request_id ?? ''
  return { id: String(id), status: data?.status || 'PENDING' }
}

/** 与 agent / 学习资源一致的错误码映射，避免把接口原文直接抛给用户 */
export function describeResourceFeedbackError(error) {
  const code = Number(error?.code)
  if (code === 10004) return '请填写目标岗位方向'
  if (code === 11002) return '该方向已提交过需求，我们正在补充'
  return error?.message || '提交失败，请稍后重试'
}
