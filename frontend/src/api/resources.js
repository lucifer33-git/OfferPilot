/**
 * 页面数据接口（对接 DEV mock，契约与真实后端保持 { code, message, data }）
 */
import { request } from './client'
import { isMockMode, normalizeBreakdowns, normalizeMarketMeta, normalizeMetrics } from './market'
import { getMyProfile, toCenterModel } from './profile'

/** 看板/首页统计：真实 `GET /dashboard`，mock 模式下由 fixtures 返回同结构数据。 */
export async function getMarketOverview() {
  const data = await request('/dashboard')
  return {
    metrics: normalizeMetrics(data?.metrics),
    marketMeta: normalizeMarketMeta(data?.market_meta),
    breakdowns: normalizeBreakdowns(data?.breakdowns),
  }
}

/**
 * 简历预览样本：mock 模式用 fixtures；
 * 真实模式后端暂无「简历预览」接口，返回 null 由页面展示预览空态，
 * 不影响模板选择、生成任务与下载（那三项走 /resume-templates 与 /resumes）。
 */
export async function getResume() {
  if (isMockMode()) return request('/resume')
  return null
}

/**
 * 个人中心：
 * - mock 模式：沿用 fixtures 的 `/user-center`（含通知、好友、会话样本）；
 * - 真实模式：后端没有 `/user-center`，由 `GET /users/me` 组装资料与额度。
 */
export async function getUserCenter() {
  if (isMockMode()) return request('/user-center')
  return toCenterModel(await getMyProfile())
}

/**
 * AI 配置：后端未配置时返回 `configured=false` + 全 null 的完整对象，
 * 直接交给页面会被当成「已配置」并显示空的“· · 密钥尾号”摘要。
 * 这里统一成：未配置 → null，已配置 → 页面视图模型（兼容 mock 的驼峰字段）。
 */
export async function getAiConfig() {
  const data = await request('/ai/config')
  if (!data || data.configured === false) return null
  return {
    provider: data.provider || '',
    baseUrl: data.baseUrl ?? data.base_url ?? '',
    model: data.model ?? data.model_name ?? '',
    apiKeyTail: data.apiKeyTail ?? data.key_hint ?? '',
    updatedAt: data.updatedAt ?? data.updated_at ?? '',
  }
}
export const saveAiConfig = (config) =>
  request('/ai/config', { method: 'PUT', body: config })
export const deleteAiConfig = () => request('/ai/config', { method: 'DELETE' })
export const testAiConnection = (config) => request('/ai/test', { method: 'POST', body: config })
