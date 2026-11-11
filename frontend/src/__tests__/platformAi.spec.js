/**
 * 平台算力接口适配层回归
 * -------------------------------------------------
 * 覆盖：配置/用量归一化、学号脱敏、预算展示、错误码与测试失败类型映射、
 * PUT 只提交变化字段且空 api_key 不覆盖、usage 的 top 参数收敛。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'

const { request } = vi.hoisted(() => ({ request: vi.fn() }))

vi.mock('@/api/client', () => ({ request }))

import {
  PLATFORM_AI_STATUS,
  describePlatformAiError,
  describeTestErrorKind,
  formatCount,
  formatLimit,
  getPlatformAiUsage,
  maskStudentId,
  normalizePlatformConfig,
  normalizePlatformStatus,
  normalizePlatformUsage,
  updatePlatformAiConfig,
} from '@/api/platformAi'

beforeEach(() => {
  request.mockReset()
})

describe('平台配置归一化', () => {
  it('按 snake_case 契约解析，状态统一为大写', () => {
    const config = normalizePlatformConfig({
      available: true,
      configured: true,
      provider: 'deepseek',
      base_url: 'https://api.deepseek.com',
      model_name: 'deepseek-chat',
      key_hint: 'abcd',
      has_key: true,
      status: 'active',
      updated_at: '2026-11-11T09:30:00+08:00',
      updated_by_student_id: '20****34',
    })

    expect(config).toMatchObject({
      available: true,
      configured: true,
      provider: 'deepseek',
      baseUrl: 'https://api.deepseek.com',
      modelName: 'deepseek-chat',
      keyHint: 'abcd',
      hasKey: true,
      status: PLATFORM_AI_STATUS.ACTIVE,
      updatedByStudentId: '20****34',
    })
  })

  it('兼容 camelCase，未知状态按未配置处理', () => {
    const config = normalizePlatformConfig({ baseUrl: 'https://x', hasKey: true, status: 'PAUSED' })
    expect(config.baseUrl).toBe('https://x')
    expect(config.hasKey).toBe(true)
    expect(config.status).toBe('')
    expect(normalizePlatformStatus(undefined)).toBe('')
  })
})

describe('用量与展示', () => {
  it('解析全局、今日、预算与 Top 用户', () => {
    const usage = normalizePlatformUsage({
      global: { call_count: 1200, token_count: 34567 },
      today: { date: '2026-11-11', call_count: 12, token_count: 345 },
      limits: {
        daily_call_limit: 0,
        daily_token_limit: 1000000,
        user_daily_call_limit: 20,
        user_daily_token_limit: 0,
      },
      top_users: [{ user_id: 7, student_id: '20****34', call_count: 6, token_count: 120 }],
    })

    expect(usage.global).toEqual({ callCount: 1200, tokenCount: 34567 })
    expect(usage.today).toEqual({ date: '2026-11-11', callCount: 12, tokenCount: 345 })
    expect(usage.limits.dailyCallLimit).toBe(0)
    expect(usage.topUsers[0]).toEqual({
      userId: '7',
      studentId: '20****34',
      callCount: 6,
      tokenCount: 120,
    })
  })

  it('预算 0 显示不限，数字带千分位', () => {
    expect(formatLimit(0)).toBe('不限')
    expect(formatLimit(20)).toBe('20')
    expect(formatCount(12345)).toBe('12,345')
  })

  it('学号脱敏：已脱敏原样保留，完整学号兜底打码', () => {
    expect(maskStudentId('20****34')).toBe('20****34')
    expect(maskStudentId('2021001234')).toBe('20****34')
    expect(maskStudentId('')).toBe('')
  })
})

describe('错误映射', () => {
  it('四类指定错误码各有文案', () => {
    expect(describePlatformAiError({ code: 60008 })).toContain('白名单')
    expect(describePlatformAiError({ code: 60009 })).toContain('今日算力已用完')
    expect(describePlatformAiError({ code: 100006 })).toContain('尚未配置')
    expect(describePlatformAiError({ code: 20008 })).toContain('超级管理员权限')
    expect(describePlatformAiError({ code: 60006 })).toContain('加密密钥')
    expect(describePlatformAiError({ code: 60001 })).toContain('先保存密钥')
  })

  it('未知错误与网络异常有兜底文案', () => {
    expect(describePlatformAiError({ code: 50000, message: '服务异常' })).toBe('服务异常')
    expect(describePlatformAiError({ code: 0 })).toContain('网络异常')
    expect(describePlatformAiError(null)).toContain('稍后重试')
  })

  it('连通性测试失败类型分开映射，不展示上游原文', () => {
    expect(describeTestErrorKind('timeout')).toContain('连接超时')
    expect(describeTestErrorKind('network')).toContain('网络不可达')
    expect(describeTestErrorKind('blocked')).toContain('安全策略拦截')
    expect(describeTestErrorKind('unavailable')).toContain('配置不可用')
    expect(describeTestErrorKind('upstream_error')).toContain('上游返回错误')
    expect(describeTestErrorKind('something_new')).toContain('稍后重试')
    expect(describeTestErrorKind('')).toBe('')
  })
})

describe('请求构造', () => {
  it('PUT 只提交传入字段，空 api_key 不覆盖已有密钥', async () => {
    request.mockResolvedValue({ provider: 'deepseek', status: 'DISABLED' })

    await updatePlatformAiConfig({
      provider: 'deepseek',
      baseUrl: 'https://api.example.com',
      apiKey: '   ',
      status: 'DISABLED',
    })

    expect(request).toHaveBeenCalledWith('/admin/ai/platform', {
      method: 'PUT',
      body: {
        provider: 'deepseek',
        base_url: 'https://api.example.com',
        status: 'DISABLED',
      },
    })
  })

  it('非空 api_key 才写入请求体', async () => {
    request.mockResolvedValue({ provider: 'deepseek' })

    await updatePlatformAiConfig({ apiKey: 'sk-new' })

    expect(request).toHaveBeenCalledWith('/admin/ai/platform', {
      method: 'PUT',
      body: { api_key: 'sk-new' },
    })
  })

  it('usage 的 top 收敛在 1–50', async () => {
    request.mockResolvedValue({})

    await getPlatformAiUsage(999)
    expect(request).toHaveBeenLastCalledWith('/admin/ai/platform/usage', { params: { top: 50 } })

    await getPlatformAiUsage(0)
    expect(request).toHaveBeenLastCalledWith('/admin/ai/platform/usage', { params: { top: 10 } })
  })
})
