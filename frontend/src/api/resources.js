/**
 * 页面数据接口（对接 DEV mock，契约与真实后端保持 { code, message, data }）
 */
import { request } from './client'
import { isMockMode, normalizeJob, normalizeMarketMeta, normalizeMetrics } from './market'
import { getMyProfile, toCenterModel } from './profile'

export const getHome = () => request('/home')

/** 看板/首页统计：真实 `GET /dashboard`，mock 模式下由 fixtures 返回同结构数据。 */
export async function getMarketOverview() {
  const data = await request('/dashboard')
  return {
    metrics: normalizeMetrics(data?.metrics),
    marketMeta: normalizeMarketMeta(data?.market_meta),
    recommendedJobs: (data?.recommended_jobs || []).map(normalizeJob),
  }
}

/**
 * 看板列表。
 * - mock 模式：沿用 fixtures 的可筛选记录；
 * - 真实模式：`GET /jobs`，关键词映射为 q，后端不支持的分类/标签由页面隐藏。
 */
export async function getDashboard(params = {}) {
  if (isMockMode()) {
    return request('/dashboard', { params })
  }

  const data = await request('/jobs', {
    params: {
      q: params.keyword,
      page: params.page,
      page_size: params.pageSize,
    },
  })

  return {
    list: (data?.items || []).map(normalizeJob),
    total: data?.total || 0,
    page: data?.page || params.page || 1,
    pageSize: data?.page_size || params.pageSize || 5,
  }
}

export const getDashboardDetail = (id) => request(`/dashboard/${id}`)

export const getStudyPlans = (params) => request('/study-plan/plans', { params })
export const getStudyResources = (params) => request('/study-plan/resources', { params })
export const getStudyDetail = (id) => request(`/study-plan/${id}`)

export const getPosts = (params) => request('/community/posts', { params })
export const getPostDetail = (id) => request(`/community/posts/${id}`)

export const getReports = (params) => request('/job-reports', { params })
export const getReportTasks = (params) => request('/job-reports/tasks', { params })
export const getReportDetail = (id) => request(`/job-reports/${id}`)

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

export const getConversations = () => request('/messages/conversations')
export const getConversation = (id) => request(`/messages/conversations/${id}`)
export const sendMessage = (id, content) =>
  request(`/messages/conversations/${id}/messages`, { method: 'POST', body: { content } })

export const getAiConfig = () => request('/ai/config')
export const saveAiConfig = (config) =>
  request('/ai/config', { method: 'PUT', body: config })
export const deleteAiConfig = () => request('/ai/config', { method: 'DELETE' })
export const testAiConnection = (config) => request('/ai/test', { method: 'POST', body: config })
