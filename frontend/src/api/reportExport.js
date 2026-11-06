/**
 * 求职报告 PDF 导出（适配层）
 * -------------------------------------------------
 * 后端已提供 `GET /api/v1/reports/{id}/files/pdf`（见 backend/app/routers/reports.py），
 * 仍保留 `VITE_REPORT_EXPORT_PATH` 覆盖能力（支持 `{id}` 占位或自动追加 id）。
 * 契约更新时只改这里，页面不感知路径。
 *
 * mock 模式走同一路径，由 `mocks/index.js` 返回最小 PDF，
 * 保证演示链路可下载；真实模式必须登录后使用。
 */
import { ApiError, downloadFile } from './client'
import { isMockMode } from './market'

const EXPORT_PATH = import.meta.env.VITE_REPORT_EXPORT_PATH || '/reports/{id}/files/pdf'

function buildPath(id) {
  const reportId = String(id || '').trim()
  if (!reportId) throw new ApiError('缺少报告 ID，无法导出', 40001)
  const encoded = encodeURIComponent(reportId)
  if (EXPORT_PATH.includes('{id}')) return EXPORT_PATH.replace('{id}', encoded)
  return `${EXPORT_PATH.replace(/\/$/, '')}/${encoded}`
}

/** 文件名去掉非法字符，避免部分浏览器截断 */
function buildFilename(title, id) {
  const base = String(title || '求职报告')
    .replace(/[\\/:*?"<>|]/g, ' ')
    .trim()
  return `${base || '求职报告'}-${id}.pdf`
}

export async function exportReportPdf(id, { title = '' } = {}) {
  const reportId = String(id || '').trim()
  if (!reportId) throw new ApiError('缺少报告 ID，无法导出', 40001)

  if (isMockMode()) {
    return downloadFile(
      `/reports/${encodeURIComponent(reportId)}/files/pdf`,
      buildFilename(title, reportId),
    )
  }

  return downloadFile(buildPath(reportId), buildFilename(title, reportId))
}

/** 导出失败给可读原因，不统一「网络错误」 */
export function describeExportError(error) {
  if (!error) return '导出失败，请稍后重试'
  if (error.code === 40101) return '登录状态已失效，请重新登录后再导出'
  if (error.code === 404) return '报告不存在或无权访问，无法导出'
  if (error.code === 50002) return '报告正在生成中，请稍后再试'
  if (error.code === 50003) return '报告生成失败或服务端缺少 LaTeX 环境，暂时无法导出'
  return error.message || '导出失败，请稍后重试'
}
