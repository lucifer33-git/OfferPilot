/**
 * 页面数据接口（对接 DEV mock，契约与真实后端保持 { code, message, data }）
 */
import { request } from './client'

export const getHome = () => request('/home')

export const getDashboard = (params) => request('/dashboard', { params })
export const getDashboardDetail = (id) => request(`/dashboard/${id}`)

export const getStudyPlans = (params) => request('/study-plan/plans', { params })
export const getStudyResources = (params) => request('/study-plan/resources', { params })
export const getStudyDetail = (id) => request(`/study-plan/${id}`)

export const getPosts = (params) => request('/community/posts', { params })
export const getPostDetail = (id) => request(`/community/posts/${id}`)

export const getReports = (params) => request('/job-reports', { params })
export const getReportTasks = (params) => request('/job-reports/tasks', { params })
export const getReportDetail = (id) => request(`/job-reports/${id}`)

export const getResume = () => request('/resume')
export const getUserCenter = () => request('/user-center')

export const getConversations = () => request('/messages/conversations')
export const getConversation = (id) => request(`/messages/conversations/${id}`)
export const sendMessage = (id, content) =>
  request(`/messages/conversations/${id}/messages`, { method: 'POST', body: { content } })

export const getAiConfig = () => request('/ai/config')
export const saveAiConfig = (config) =>
  request('/ai/config', { method: 'PUT', body: config })
export const deleteAiConfig = () => request('/ai/config', { method: 'DELETE' })
export const testAiConnection = (config) => request('/ai/test', { method: 'POST', body: config })
