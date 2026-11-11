/**
 * 平台级 AI 算力接口适配层（仅 SUPER_ADMIN）
 * -------------------------------------------------
 * 契约以 `backend/docs/api/40-platform-ai.md` 为准：
 * - GET    /admin/ai/platform        读取平台配置（密钥只回后四位）
 * - PUT    /admin/ai/platform        按需更新，传了才覆盖
 * - POST   /admin/ai/platform/test   连通性测试，不返回上游原文
 * - GET    /admin/ai/platform/usage  全局 / 今日用量与 Top N 用户
 *
 * 页面只消费本文件归一化后的模型；错误码与测试失败原因也集中在这里映射。
 */
import { request } from './client'

const PLATFORM_AI_PATH = '/admin/ai/platform'

/** 平台配置状态 */
export const PLATFORM_AI_STATUS = Object.freeze({
  ACTIVE: 'ACTIVE',
  DISABLED: 'DISABLED',
})

/** 常见服务商预设：仅作为输入建议，允许自由填写其它网关标识 */
export const PROVIDER_PRESETS = Object.freeze([
  'deepseek',
  'dashscope',
  'openai-compatible',
  'ollama',
])

/** 平台算力相关错误码 → 可读文案 */
export const PLATFORM_AI_ERROR_MESSAGES = Object.freeze({
  10001: '提交内容不符合要求，请检查服务商、地址与模型名',
  100006: '平台尚未配置可用的 AI 模型',
  20008: '需要超级管理员权限才能管理平台算力',
  60001: '平台尚未配置 AI 密钥，请先保存密钥后再启用',
  60006: '服务端缺少加密密钥，暂时无法保存或读取密钥',
  60008: '该地址不在允许的白名单内，请检查协议与域名',
  60009: '平台今日算力已用完，请明日再试',
})

/** 连通性测试失败类型 → 可读文案（不展示上游响应原文） */
export const TEST_ERROR_KIND_MESSAGES = Object.freeze({
  timeout: '连接超时：上游在规定时间内没有响应',
  network: '网络不可达：无法与上游建立连接',
  blocked: '地址被安全策略拦截，请检查 base_url 与白名单',
  unavailable: '配置不可用：请确认已保存密钥且服务已启用',
  upstream_error: '上游返回错误，请检查服务商状态与模型名',
})

function text(value) {
  return String(value ?? '').trim()
}

function count(value) {
  const number = Number(value)
  return Number.isFinite(number) && number >= 0 ? Math.trunc(number) : 0
}

/** 归一化状态；未知值返回空串，页面按「未配置」展示 */
export function normalizePlatformStatus(value) {
  const raw = text(value).toUpperCase()
  if (raw === PLATFORM_AI_STATUS.ACTIVE || raw === PLATFORM_AI_STATUS.DISABLED) return raw
  return ''
}

/** 归一化平台配置；兼容 camelCase 字段但以 snake_case 契约为主 */
export function normalizePlatformConfig(data) {
  const payload = data || {}
  return {
    available: Boolean(payload.available),
    configured: Boolean(payload.configured),
    provider: text(payload.provider),
    baseUrl: text(payload.base_url ?? payload.baseUrl),
    modelName: text(payload.model_name ?? payload.modelName),
    keyHint: text(payload.key_hint ?? payload.keyHint),
    hasKey: Boolean(payload.has_key ?? payload.hasKey),
    status: normalizePlatformStatus(payload.status),
    updatedAt: text(payload.updated_at ?? payload.updatedAt),
    updatedByStudentId: text(payload.updated_by_student_id ?? payload.updatedByStudentId),
  }
}

/** 归一化用量响应 */
export function normalizePlatformUsage(data) {
  const payload = data || {}
  const global = payload.global || {}
  const today = payload.today || {}
  const limits = payload.limits || {}
  return {
    global: {
      callCount: count(global.call_count ?? global.callCount),
      tokenCount: count(global.token_count ?? global.tokenCount),
    },
    today: {
      date: text(today.date),
      callCount: count(today.call_count ?? today.callCount),
      tokenCount: count(today.token_count ?? today.tokenCount),
    },
    limits: {
      dailyCallLimit: count(limits.daily_call_limit ?? limits.dailyCallLimit),
      dailyTokenLimit: count(limits.daily_token_limit ?? limits.dailyTokenLimit),
      userDailyCallLimit: count(limits.user_daily_call_limit ?? limits.userDailyCallLimit),
      userDailyTokenLimit: count(limits.user_daily_token_limit ?? limits.userDailyTokenLimit),
    },
    topUsers: (Array.isArray(payload.top_users ?? payload.topUsers)
      ? (payload.top_users ?? payload.topUsers)
      : []
    ).map((item) => ({
      userId: text(item?.user_id ?? item?.userId),
      // 后端已脱敏；前端再用 maskStudentId 兜一次，避免未来返回完整学号时泄露
      studentId: text(item?.student_id ?? item?.studentId),
      callCount: count(item?.call_count ?? item?.callCount),
      tokenCount: count(item?.token_count ?? item?.tokenCount),
    })),
  }
}

/** 归一化连通性测试结果 */
export function normalizePlatformTest(data) {
  const payload = data || {}
  return {
    ok: Boolean(payload.ok),
    provider: text(payload.provider),
    modelName: text(payload.model_name ?? payload.modelName),
    latencyMs: count(payload.latency_ms ?? payload.latencyMs),
    upstreamStatus:
      payload.upstream_status == null && payload.upstreamStatus == null
        ? null
        : count(payload.upstream_status ?? payload.upstreamStatus),
    errorKind: text(payload.error_kind ?? payload.errorKind),
  }
}

/** 学号脱敏：后端已脱敏则原样保留，完整 10 位学号兜底打码（与后端 20****34 口径一致） */
export function maskStudentId(value) {
  const raw = text(value)
  if (!raw) return ''
  if (raw.includes('*')) return raw
  if (/^\d{10}$/.test(raw)) return `${raw.slice(0, 2)}****${raw.slice(-2)}`
  return raw
}

/** 用量数字：千分位展示；非数字按 0 */
export function formatCount(value) {
  return new Intl.NumberFormat('zh-CN').format(count(value))
}

/** 预算上限：0 表示不限 */
export function formatLimit(value) {
  const number = count(value)
  return number > 0 ? formatCount(number) : '不限'
}

/** 时间展示：解析失败时原样返回，不编造时间 */
export function formatDateTime(value) {
  const raw = text(value)
  if (!raw) return '—'
  const date = new Date(raw)
  if (Number.isNaN(date.getTime())) return raw
  return date.toLocaleString('zh-CN', { hour12: false })
}

/** 测试失败原因：按 error_kind 映射，未知类型给通用文案 */
export function describeTestErrorKind(kind) {
  const key = text(kind)
  if (!key) return ''
  return TEST_ERROR_KIND_MESSAGES[key] || '连通性测试失败，请稍后重试'
}

/** 平台算力接口错误 → 可读文案 */
export function describePlatformAiError(error) {
  if (!error) return '操作失败，请稍后重试'
  if (error.code === 0) return error.message || '网络异常，请检查网络后重试'
  const mapped = PLATFORM_AI_ERROR_MESSAGES[error.code]
  if (mapped) return mapped
  return text(error.message) || '操作失败，请稍后重试'
}

/** 读取平台配置 */
export async function getPlatformAiConfig() {
  const data = await request(PLATFORM_AI_PATH)
  return normalizePlatformConfig(data)
}

/**
 * 更新平台配置；只提交明确传入的字段。
 * `api_key` 为空表示不修改已有密钥。
 * @param {{ provider?: string, baseUrl?: string, modelName?: string, apiKey?: string, status?: string }} patch
 */
export async function updatePlatformAiConfig(patch = {}) {
  const body = {}
  if (patch.provider !== undefined) body.provider = text(patch.provider)
  if (patch.baseUrl !== undefined) body.base_url = text(patch.baseUrl)
  if (patch.modelName !== undefined) body.model_name = text(patch.modelName)
  if (patch.apiKey !== undefined && text(patch.apiKey)) body.api_key = text(patch.apiKey)
  if (patch.status !== undefined) body.status = patch.status

  const data = await request(PLATFORM_AI_PATH, { method: 'PUT', body })
  return normalizePlatformConfig(data)
}

/** 连通性测试 */
export async function testPlatformAi() {
  const data = await request(`${PLATFORM_AI_PATH}/test`, { method: 'POST' })
  return normalizePlatformTest(data)
}

/** 用量统计；top 为按当日调用次数取前 N 个用户 */
export async function getPlatformAiUsage(top = 10) {
  const limit = Math.min(Math.max(count(top) || 10, 1), 50)
  const data = await request(`${PLATFORM_AI_PATH}/usage`, {
    params: { top: limit },
  })
  return normalizePlatformUsage(data)
}
