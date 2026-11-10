/**
 * 反馈适配层：类型/状态归一化、错误原因、回执
 */
import { describe, expect, it } from 'vitest'

import {
  FEEDBACK_STATUS,
  FEEDBACK_TYPES,
  describeFeedbackError,
  feedbackStatusLabel,
  feedbackTypeLabel,
  normalizeFeedbackItem,
  normalizeFeedbackStatus,
  normalizeFeedbackType,
} from '@/api/feedback'

describe('反馈类型与状态', () => {
  it('四种反馈类型固定', () => {
    expect(FEEDBACK_TYPES.map((item) => item.label)).toEqual([
      '功能建议',
      'Bug 反馈',
      '内容纠错',
      '其他',
    ])
  })

  it('兼容大小写与别名，未知类型归为其他', () => {
    expect(normalizeFeedbackType('feature')).toBe('FEATURE_SUGGESTION')
    expect(normalizeFeedbackType('bug_report')).toBe('PROBLEM_REPORT')
    expect(normalizeFeedbackType('CONTENT_ERROR')).toBe('CONTENT_CORRECTION')
    expect(normalizeFeedbackType('PROBLEM_REPORT')).toBe('PROBLEM_REPORT')
    expect(normalizeFeedbackType('unknown')).toBe('OTHER')
    expect(feedbackTypeLabel('issue')).toBe('Bug 反馈')
  })

  it('处理状态固定四态且文案独立', () => {
    expect(Object.values(FEEDBACK_STATUS)).toEqual([
      'NEW',
      'PROCESSING',
      'RESOLVED',
      'CLOSED',
    ])
    expect(feedbackStatusLabel('new')).toBe('待处理')
    expect(feedbackStatusLabel('resolved')).toBe('已解决')
    expect(normalizeFeedbackStatus('weird')).toBe('NEW')
  })
})

describe('反馈条目归一化', () => {
  it('snake_case 字段映射为页面模型', () => {
    const item = normalizeFeedbackItem({
      feedback_id: 'FB-1',
      category: 'BUG',
      content: '按钮点不动',
      contact_info: '13800138000',
      page_path: '/study-plan',
      state: 'PROCESSING',
      school_key: 'BUPT',
      school_name: '北京邮电大学',
      created_at: '2026-11-05T10:00:00+08:00',
      handler_note: '已复现',
    })
    expect(item).toMatchObject({
      id: 'FB-1',
      type: 'PROBLEM_REPORT',
      typeLabel: 'Bug 反馈',
      status: 'PROCESSING',
      statusLabel: '处理中',
      pagePath: '/study-plan',
      schoolKey: 'BUPT',
      schoolName: '北京邮电大学',
      handlerNote: '已复现',
    })
  })

  it('空对象/非法输入返回 null', () => {
    expect(normalizeFeedbackItem(null)).toBeNull()
    expect(normalizeFeedbackItem('x')).toBeNull()
  })
})

describe('反馈错误原因', () => {
  it('按错误码给出具体原因，不统一为提交失败', () => {
    expect(describeFeedbackError({ code: 10004, message: '限流' })).toContain('过于频繁')
    expect(describeFeedbackError({ code: 10001, message: 'bad' })).toContain('不符合要求')
    expect(describeFeedbackError({ code: 40101, message: 'expired' })).toContain('重新登录')
  })

  it('网络异常保留可读提示，未知码透出后端 message', () => {
    expect(describeFeedbackError({ code: 0, message: '请求超时' })).toBe('请求超时')
    expect(describeFeedbackError({ code: 70001, message: '反馈内容包含敏感信息' })).toBe(
      '反馈内容包含敏感信息',
    )
  })
})
