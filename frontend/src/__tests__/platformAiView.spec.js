/**
 * 平台算力控制台页面回归
 * -------------------------------------------------
 * 覆盖：状态区密钥只显示尾号、用量数字与脱敏学号、
 * 保存时 api_key 仅在输入后提交、连通性测试失败按 error_kind 展示。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'

const { getMyProfile } = vi.hoisted(() => ({ getMyProfile: vi.fn() }))
const platformApi = vi.hoisted(() => ({
  getPlatformAiConfig: vi.fn(),
  getPlatformAiUsage: vi.fn(),
  updatePlatformAiConfig: vi.fn(),
  testPlatformAi: vi.fn(),
}))

vi.mock('@/api/profile', () => ({ getMyProfile }))
vi.mock('@/api/platformAi', async (importOriginal) => ({
  ...(await importOriginal()),
  ...platformApi,
}))

import { setSession } from '@/composables/useAuth'
import PlatformAiView from '@/views/admin_page/PlatformAiView.vue'

const CONFIG = {
  available: true,
  configured: true,
  provider: 'deepseek',
  baseUrl: 'https://api.deepseek.com',
  modelName: 'deepseek-chat',
  keyHint: 'abcd',
  hasKey: true,
  status: 'ACTIVE',
  updatedAt: '2026-11-11T09:30:00+08:00',
  updatedByStudentId: '20****34',
}

const USAGE = {
  global: { callCount: 1200, tokenCount: 34567 },
  today: { date: '2026-11-11', callCount: 12, tokenCount: 345 },
  limits: {
    dailyCallLimit: 0,
    dailyTokenLimit: 1000000,
    userDailyCallLimit: 20,
    userDailyTokenLimit: 0,
  },
  topUsers: [{ userId: '7', studentId: '20****34', callCount: 6, tokenCount: 120 }],
}

async function mountView() {
  const wrapper = mount(PlatformAiView)
  await flushPromises()
  await nextTick()
  return wrapper
}

function buttonByText(wrapper, text) {
  const button = wrapper.findAll('button').find((node) => node.text().includes(text))
  expect(button).toBeTruthy()
  return button
}

beforeEach(() => {
  localStorage.clear()
  getMyProfile.mockReset()
  Object.values(platformApi).forEach((mock) => mock.mockReset())

  setSession('access-token', { role: 'SUPER_ADMIN' }, 'refresh-token', 3600)
  getMyProfile.mockResolvedValue({ role: 'SUPER_ADMIN' })
  platformApi.getPlatformAiConfig.mockResolvedValue({ ...CONFIG })
  platformApi.getPlatformAiUsage.mockResolvedValue(JSON.parse(JSON.stringify(USAGE)))
  platformApi.updatePlatformAiConfig.mockResolvedValue({ ...CONFIG })
  platformApi.testPlatformAi.mockResolvedValue({
    ok: false,
    provider: 'deepseek',
    modelName: 'deepseek-chat',
    latencyMs: 1200,
    upstreamStatus: null,
    errorKind: 'timeout',
  })
})

describe('平台算力控制台', () => {
  it('状态区只显示密钥尾号，不出现明文', async () => {
    const wrapper = await mountView()

    expect(wrapper.text()).toContain('•••• abcd')
    expect(wrapper.text()).toContain('已启用')
    expect(wrapper.text()).toContain('20****34')
    expect(wrapper.text()).not.toContain('sk-')

    wrapper.unmount()
  })

  it('用量区展示累计、今日、预算与脱敏 Top 用户', async () => {
    const wrapper = await mountView()

    expect(wrapper.text()).toContain('1,200')
    expect(wrapper.text()).toContain('12')
    expect(wrapper.text()).toContain('不限')
    expect(wrapper.text()).toContain('Top 10 用户')
    expect(wrapper.text()).toContain('20****34')

    wrapper.unmount()
  })

  it('保存时 api_key 为空不覆盖，输入后才提交', async () => {
    const wrapper = await mountView()
    const inputs = wrapper.findAll('input')
    // 依次为：服务商、模型名、base_url、api_key、用量 Top 选择
    await inputs[3].setValue('sk-new-secret')
    await nextTick()

    await buttonByText(wrapper, '保存配置').trigger('click')
    await flushPromises()

    expect(platformApi.updatePlatformAiConfig).toHaveBeenCalledWith({ apiKey: 'sk-new-secret' })

    wrapper.unmount()
  })

  it('连通性测试失败按 error_kind 展示耗时与原因', async () => {
    const wrapper = await mountView()

    await buttonByText(wrapper, '开始测试').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('连接失败')
    expect(wrapper.text()).toContain('1200 ms')
    expect(wrapper.text()).toContain('连接超时')

    wrapper.unmount()
  })
})
