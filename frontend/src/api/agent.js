/**
 * 智能体命令入口（`POST /api/v1/agent/commands`）
 * -------------------------------------------------
 * 契约见 `backend/docs/api/30-agent.md`：命令解析、知识库检索与 `/gaps` 技能缺口
 * 全部由后端完成，前端只提交输入框原文并渲染返回的 answer / skills / suggestions。
 * `/help`、`/metric`、`/resources` 不调用模型，未配置 BYOK 时同样可用。
 */
import { request } from './client'

export async function runAgentCommand(command) {
  const data = await request('/agent/commands', { method: 'POST', body: { command } })

  return {
    command: data?.command || command.trim(),
    intent: data?.intent || '',
    answer: data?.answer || '',
    entries: Array.isArray(data?.entries) ? data.entries : [],
    // 仅 `/help` 返回 skills；字段为后端 snake_case
    skills: Array.isArray(data?.skills) ? data.skills : [],
    suggestions: Array.isArray(data?.suggestions) ? data.suggestions : [],
    requiresAuth: Boolean(data?.requires_auth),
    authenticated: Boolean(data?.authenticated),
    modelUsed: Boolean(data?.model_used),
  }
}

/** 命令错误码 → 可读文案，避免把服务端原始报错直接抛给用户 */
export function describeAgentError(error) {
  if (error?.code === 10010) {
    return error.message || '不支持该命令，请发送 /help 查看可用命令'
  }
  if (error?.code === 10001) {
    return error.message || '命令参数不符合要求，请缩短后重试'
  }
  if (error?.code === 20001) return '查看能力缺口需要先登录'
  return error?.message || '命令服务暂时不可用，请稍后重试'
}
