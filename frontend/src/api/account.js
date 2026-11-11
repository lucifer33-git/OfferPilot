/**
 * 账号安全接口适配层
 * -------------------------------------------------
 * 契约：`PUT /api/v1/users/me/password`（backend/docs/api/01-user-api.md §3.3）
 * - 请求体固定为 `{ old_password, new_password }`；
 * - 成功返回 `data.changed` 与 `data.revoked_sessions`，后端吊销该用户全部会话；
 * - 错误码：422/30017 原密码不正确、422/30018 新旧密码相同、422/30004 强度不足、
 *   429/20010 连续失败被临时锁定。
 */
import { request } from './client'

/** 与后端错误码表对齐的文案；其余错误统一走通用失败提示并允许重试 */
export const PASSWORD_ERROR_MESSAGES = Object.freeze({
  30017: '旧密码不正确，请重新输入',
  30018: '新密码不能与当前密码相同',
  30004: '新密码不符合安全策略：需 8–64 位，且同时包含字母和数字',
  20010: '尝试次数过多，请稍后再试',
})

/** 连续输错被锁定：页面据此禁用提交按钮 */
export const PASSWORD_LOCKED_CODE = 20010

/** 新旧密码相同：供表单校验与服务端错误码共用同一文案 */
export const PASSWORD_SAME_AS_OLD_MESSAGE = PASSWORD_ERROR_MESSAGES[30018]

/**
 * 修改当前登录用户的密码。
 * @param {{ oldPassword: string, newPassword: string }} payload
 * @returns {Promise<number>} 被吊销的会话数量（后端未返回时按 0 处理）
 */
export async function changeMyPassword({ oldPassword, newPassword }) {
  const data = await request('/users/me/password', {
    method: 'PUT',
    body: {
      old_password: oldPassword,
      new_password: newPassword,
    },
  })
  return Number(data?.revoked_sessions) || 0
}

/**
 * 错误码 → 可读文案（全部按错误码映射，不依赖后端文案字符串）。
 * 三类需要区分：原密码不正确 / 新旧密码相同 / 新密码强度不足；
 * 其余（网络异常、5xx、未知码）返回通用文案，页面保持可重试。
 * @param {Error & { code?: number }} error
 */
export function describePasswordError(error) {
  return PASSWORD_ERROR_MESSAGES[error?.code] || '密码修改失败，请稍后重试'
}
