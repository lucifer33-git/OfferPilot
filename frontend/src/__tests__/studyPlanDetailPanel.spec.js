/**
 * 学习规划详情：生成中 → 失败 的轮询切换
 * -------------------------------------------------
 * 服务重启后后台任务会被标记为 FAILED/generation_interrupted；
 * 页面必须按 status / error_code 停止轮询并显示可重试，而不是一直转圈。
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const { getStudyPlanDetail } = vi.hoisted(() => ({ getStudyPlanDetail: vi.fn() }))

vi.mock('@/api/studyPlans', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, getStudyPlanDetail }
})
vi.mock('@/api/learningResources', () => ({
  getPlanRecommendations: vi.fn().mockResolvedValue({ items: [] }),
}))
vi.mock('@/api/resourceFeedback', () => ({
  describeResourceFeedbackError: () => '',
  submitResourceRequest: vi.fn(),
}))

import StudyPlanDetailPanel from '@/views/studyplan_page/components/StudyPlanDetailPanel.vue'

function detail(overrides = {}) {
  return {
    id: 'plan-1',
    title: '前端开发工程师 · 知识点学习规划',
    goal: '目标岗位：前端开发工程师',
    status: '生成中',
    statusRaw: 'GENERATING',
    generating: true,
    failed: false,
    isPlaceholder: false,
    generation: {
      stage: 'generating',
      stageLabel: '正在生成知识点与练习',
      elapsedSeconds: 3,
      errorCode: '',
      errorText: '',
    },
    progress: 0,
    tasks: [],
    outline: [],
    practice: null,
    targetTitle: '前端开发工程师',
    updatedAt: '',
    template: { isTemplate: false },
    ...overrides,
  }
}

beforeEach(() => {
  vi.useFakeTimers()
  getStudyPlanDetail.mockReset()
})

afterEach(() => {
  vi.useRealTimers()
})

describe('StudyPlanDetailPanel 生成状态', () => {
  it('轮询到 FAILED 时切换到失败态并提示重试', async () => {
    getStudyPlanDetail.mockResolvedValueOnce(detail())
    const wrapper = mount(StudyPlanDetailPanel, { props: { planId: 'plan-1' } })
    await flushPromises()

    expect(wrapper.text()).toContain('正在生成知识点与练习')

    getStudyPlanDetail.mockResolvedValue(
      detail({
        status: '生成失败',
        statusRaw: 'FAILED',
        generating: false,
        failed: true,
        generation: {
          stage: 'failed',
          stageLabel: '生成失败',
          elapsedSeconds: 12,
          retryable: true,
          errorCode: 'generation_interrupted',
          errorText: '服务重启导致生成中断，请重新发起',
        },
      }),
    )
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()

    expect(wrapper.text()).toContain('生成失败')
    expect(wrapper.text()).toContain('服务重启导致生成中断')
    expect(wrapper.text()).toContain('重新生成')
    expect(wrapper.emitted('updated')).toBeTruthy()

    // 失败后必须停止轮询，不能永远转圈
    const callsAfterFailure = getStudyPlanDetail.mock.calls.length
    await vi.advanceTimersByTimeAsync(4000)
    expect(getStudyPlanDetail.mock.calls.length).toBe(callsAfterFailure)

    wrapper.unmount()
  })
})
