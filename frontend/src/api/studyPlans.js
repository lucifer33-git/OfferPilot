/**
 * 学习规划接口
 * -------------------------------------------------
 * 契约（backend `app/routers/study_plans.py`）：
 * - GET   /study-plans → data.items[]（progress_percent / created_at）
 * - GET   /study-plans/{id} → data.plan（含 progress 与 tasks[]）
 * - POST  /study-plans → 202 data.plan（后台生成，按 id 轮询详情）
 * - PATCH /study-plans/{id}/tasks/{task_id} → data.task
 *
 * 任务（tasks[]）自 v2 起是“知识点”，字段：
 * title / category / summary / key_points / exercises / source_hint。
 * 旧数据没有这些字段时用 description 兜底，保证历史计划可正常渲染。
 *
 * mock 模式继续读 `/study-plan/*` 样本；资源检索接口后端尚未发布，
 * 真实模式下不渲染资源区块（页面按 isMockMode 判断）。
 */
import { request } from './client'
import { isMockMode } from './market'
import { formatDate } from '@/utils/datetime'
import { resolveTemplateInfo } from '@/utils/generation'

const PLAN_STATUS = {
  GENERATING: '生成中',
  ACTIVE: '进行中',
  FAILED: '生成失败',
  ARCHIVED: '已归档',
}
const GENERATION_STAGE_LABELS = {
  queued: '正在准备画像与技能差距',
  generating: '正在生成知识点与练习',
  validating: '正在校验内容并保存',
  done: '已完成',
  failed: '生成失败',
}
export const TASK_STATUS = { TODO: '待开始', DOING: '进行中', DONE: '已完成' }
const PRIORITY_LABELS = { HIGH: '高', MEDIUM: '中', LOW: '低' }

/** 归一化后台生成进度：生成中与失败两种状态才需要展示 */
export function normalizeGeneration(generation, statusRaw) {
  if (!generation && statusRaw !== 'GENERATING' && statusRaw !== 'FAILED') return null
  const meta = generation || {}
  const stage = meta.stage || (statusRaw === 'GENERATING' ? 'generating' : 'failed')
  const elapsed = Number(meta.elapsed_seconds)
  return {
    stage,
    stageLabel: meta.stage_label || GENERATION_STAGE_LABELS[stage] || '正在生成',
    startedAt: meta.started_at || '',
    elapsedSeconds: Number.isFinite(elapsed) ? elapsed : null,
    retryable: Boolean(meta.retryable),
    errorCode: meta.error_code || '',
    errorText: meta.error_text || '',
  }
}

/** 失败原因：超时、质量校验与普通失败分别给不同文案 */
export function describeGenerationFailure(generation) {
  if (!generation) return '生成失败，请稍后重试'
  if (generation.errorCode === 'generation_timeout') {
    return '生成超时，模型这次没有返回完整内容，可以重试一次'
  }
  if (generation.errorCode === '60010') {
    return generation.errorText || '生成内容未通过质量校验，请重试'
  }
  return generation.errorText || '生成失败，请稍后重试'
}

/** 知识点类型：值来自后端枚举，label 与配色在组件内完成 */
export const KNOWLEDGE_CATEGORY_META = {
  concept: { label: '概念理解' },
  method: { label: '方法与步骤' },
  calculation: { label: '计算与推导' },
  application: { label: '应用与案例' },
  common_error: { label: '易错点' },
}

/** 练习难度：basic / medium / hard */
export const EXERCISE_DIFFICULTY_META = {
  basic: { label: '基础' },
  medium: { label: '进阶' },
  hard: { label: '挑战' },
}

export const STUDY_FOCUS_OPTIONS = [
  { value: 'SKILL_GAP', label: '技能差距' },
  { value: 'PROJECT', label: '项目实践' },
  { value: 'INTERVIEW', label: '面试准备' },
  { value: 'APPLICATION', label: '投递申请' },
]

/**
 * 归一化单个知识点：兼容 v2 新字段与旧数据的 description / estimated_hours。
 * 时长与周次不再进入前端模型，旧字段在读取时直接丢弃。
 */
export function normalizeKnowledgePoint(task = {}) {
  const category = KNOWLEDGE_CATEGORY_META[task.category] ? task.category : 'concept'
  const keyPoints = Array.isArray(task.key_points)
    ? task.key_points.map((item) => String(item || '').trim()).filter(Boolean)
    : []
  const exercises = Array.isArray(task.exercises)
    ? task.exercises
        .map((item) => {
          const difficulty = EXERCISE_DIFFICULTY_META[item?.difficulty]
            ? item.difficulty
            : 'basic'
          return {
            question: String(item?.question || '').trim(),
            answer: String(item?.answer || '').trim(),
            explanation: String(item?.explanation || '').trim(),
            difficulty,
            difficultyLabel: EXERCISE_DIFFICULTY_META[difficulty].label,
          }
        })
        .filter((item) => item.question)
    : []

  return {
    id: task.id,
    title: task.title || '未命名知识点',
    category,
    categoryLabel: KNOWLEDGE_CATEGORY_META[category].label,
    // 旧版任务把正文写在 description；key_points 为空时提示重新生成
    summary: String(task.summary || task.description || '').trim(),
    keyPoints,
    needsRebuild: Boolean(task.needs_rebuild) || keyPoints.length === 0,
    exercises,
    sourceHint: task.source_hint || '',
    skillName: task.skill_name || '',
    priority: PRIORITY_LABELS[task.priority] || task.priority || '',
    status: TASK_STATUS[task.status] || task.status || '',
    rawStatus: task.status,
  }
}

export async function getStudyPlans({ page = 1, pageSize = 5 } = {}) {
  if (isMockMode()) {
    const data = await request('/study-plan/plans', { params: { page, pageSize } })
    return {
      list: (data?.list || []).map((item) => ({
        ...item,
        footNote: item.dueDate ? `截止 ${item.dueDate}` : '',
      })),
      total: data?.total || 0,
    }
  }

  const data = await request('/study-plans', { params: { page, page_size: pageSize } })
  return {
    list: (data?.items || []).map((item) => {
      const statusRaw = item.status || ''
      return {
        id: item.id,
        title: item.title || item.target_job_title || '未命名计划',
        status: PLAN_STATUS[statusRaw] || statusRaw,
        statusRaw,
        generating: statusRaw === 'GENERATING',
        failed: statusRaw === 'FAILED',
        isPlaceholder: Boolean(item.is_placeholder),
        generation: normalizeGeneration(item.generation, statusRaw),
        goal: item.target_job_title ? `目标岗位：${item.target_job_title}` : '未指定目标岗位',
        progress: item.progress_percent ?? 0,
        // 列表接口不返回任务计数与截止日期，页面据此隐藏对应行
        tasksDone: null,
        tasksTotal: null,
        footNote: `创建 ${formatDate(item.created_at)}`,
      }
    }),
    total: data?.total || 0,
  }
}

export async function getStudyPlanDetail(id) {
  if (isMockMode()) {
    const data = await request(`/study-plan/${id}`)
    return {
      id: data?.id,
      title: data?.title || '未命名计划',
      status: data?.status || '',
      progress: data?.progress ?? 0,
      goal: data?.goal || '',
      targetTitle: data?.targetTitle || String(data?.goal || '').replace('目标岗位：', ''),
      tasks: [],
      outline: data?.detail?.outline || [],
      practice: data?.detail?.practice || null,
      updatedAt: data?.updatedAt || '',
      template: resolveTemplateInfo(data),
    }
  }

  const data = await request(`/study-plans/${id}`)
  const plan = data?.plan || {}
  const statusRaw = plan.status || ''
  return {
    id: plan.id,
    title: plan.title || plan.target_job_title || '未命名计划',
    status: PLAN_STATUS[statusRaw] || statusRaw,
    statusRaw,
    generating: statusRaw === 'GENERATING',
    failed: statusRaw === 'FAILED',
    generation: normalizeGeneration(plan.generation, statusRaw),
    isPlaceholder: Boolean(plan.is_placeholder),
    generatedBy: plan.generated_by || '',
    templateReason: plan.template?.degrade_reason || plan.generator?.degrade_reason || '',
    templateReasonText:
      plan.template?.degrade_reason_text || plan.generator?.degrade_reason || '',
    progress: plan.progress?.percent ?? 0,
    goal: plan.target_job_title ? `目标岗位：${plan.target_job_title}` : '未指定目标岗位',
    targetTitle: plan.target_job_title || '',
    tasks: (plan.tasks || []).map(normalizeKnowledgePoint),
    outline: [],
    practice: null,
    updatedAt: formatDate(plan.updated_at),
    template: resolveTemplateInfo(plan),
  }
}

/** 任务状态更新：TODO / DOING / DONE（真实模式） */
export async function updateStudyTask(planId, taskId, status) {
  if (import.meta.env.DEV) {
    if (isMockMode()) throw new Error('mock 模式未提供任务更新接口，请切换真实模式')
  }
  const data = await request(`/study-plans/${planId}/tasks/${taskId}`, {
    method: 'PATCH',
    body: { status },
  })
  return data?.task || null
}

/** 创建学习规划（202）：后台生成，返回计划与“是否复用了进行中的任务”标记 */
export async function createStudyPlan(payload) {
  if (import.meta.env.DEV) {
    if (isMockMode()) throw new Error('mock 模式未提供学习规划创建接口，请切换真实模式')
  }
  const data = await request('/study-plans', { method: 'POST', body: payload })
  return {
    plan: data?.plan || null,
    inProgress: Boolean(data?.in_progress),
  }
}

export function describeStudyError(error) {
  if (error?.code === 40001) return '学习规划不存在或已删除'
  if (error?.code === 10003) return error.message || '任务数量已达上限'
  if (error?.code === 10004) return '操作过于频繁，请稍后再试'
  if (error?.code === 60010) return error.message || '生成内容未通过质量校验，请重试'
  return error?.message || '学习规划操作失败，请稍后重试'
}
