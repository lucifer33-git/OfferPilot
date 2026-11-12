/**
 * 学习规划后台生成：API 归一化与失败文案
 * -------------------------------------------------
 * 覆盖：
 * 1. GENERATING / FAILED 的进度字段归一化；
 * 2. 超时、质量校验、普通失败三种文案可区分；
 * 3. 创建接口返回 { plan, inProgress }，详情带状态与模板标记。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'

const { request } = vi.hoisted(() => ({ request: vi.fn() }))

vi.mock('@/api/client', () => ({ request }))
vi.mock('@/api/market', () => ({ isMockMode: () => false }))

import {
  createStudyPlan,
  describeGenerationFailure,
  getStudyPlanDetail,
  normalizeGeneration,
} from '@/api/studyPlans'

beforeEach(() => {
  request.mockReset()
})

describe('normalizeGeneration', () => {
  it('生成中缺少后端字段时给出阶段文案', () => {
    const generation = normalizeGeneration(null, 'GENERATING')
    expect(generation.stage).toBe('generating')
    expect(generation.stageLabel).toBe('正在生成知识点与练习')
    expect(generation.retryable).toBe(false)
  })

  it('失败状态保留原因与可重试标记', () => {
    const generation = normalizeGeneration(
      {
        stage: 'failed',
        stage_label: '生成失败',
        elapsed_seconds: 42,
        retryable: true,
        error_code: 'generation_timeout',
        error_text: '生成超时，请稍后重试',
      },
      'FAILED',
    )
    expect(generation.elapsedSeconds).toBe(42)
    expect(generation.retryable).toBe(true)
    expect(describeGenerationFailure(generation)).toContain('超时')
  })

  it('已完成计划不返回进度对象', () => {
    expect(normalizeGeneration(null, 'ACTIVE')).toBeNull()
  })
})

describe('describeGenerationFailure', () => {
  it('质量校验与普通失败文案不同', () => {
    expect(
      describeGenerationFailure({ errorCode: '60010', errorText: '内容未通过校验' }),
    ).toBe('内容未通过校验')
    expect(describeGenerationFailure({ errorCode: 'generation_failed' })).toBe(
      '生成失败，请稍后重试',
    )
    expect(describeGenerationFailure(null)).toContain('请稍后重试')
  })
})

describe('创建与详情接口', () => {
  it('创建返回计划与进行中标记', async () => {
    request.mockResolvedValue({
      plan: { id: 'plan-1', status: 'GENERATING', generation: { stage: 'queued' } },
      in_progress: true,
    })
    const result = await createStudyPlan({ target_job_title: '前端开发工程师' })

    expect(request).toHaveBeenCalledWith('/study-plans', {
      method: 'POST',
      body: { target_job_title: '前端开发工程师' },
    })
    expect(result.plan.id).toBe('plan-1')
    expect(result.inProgress).toBe(true)
  })

  it('详情映射状态、生成进度与模板标记', async () => {
    request.mockResolvedValue({
      plan: {
        id: 'plan-2',
        title: '前端 · 知识点学习规划',
        status: 'GENERATING',
        progress: { percent: 0 },
        generation: {
          stage: 'generating',
          stage_label: '正在生成知识点与练习',
          elapsed_seconds: 12,
        },
        tasks: [],
      },
    })
    const detail = await getStudyPlanDetail('plan-2')

    expect(detail.statusRaw).toBe('GENERATING')
    expect(detail.status).toBe('生成中')
    expect(detail.generating).toBe(true)
    expect(detail.generation.elapsedSeconds).toBe(12)
    expect(detail.isPlaceholder).toBe(false)
  })
})
