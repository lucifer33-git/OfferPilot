/**
 * 个人资料 · 学校只读回归
 * -------------------------------------------------
 * 学校由注册邀请码决定（后端 `users.school_code` 为权威值）：
 * - 资料页不再渲染可编辑的学校输入框，改为只读文本 + 说明小字；
 * - 提交载荷不包含 `school` / `school_code`，避免触发后端 422/10001；
 * - 展示名统一走 `constants/schools.js` 映射，历史脏值不进入界面。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

vi.mock('@/api/meta', () => ({
  getCities: vi.fn(async () => ({ cities: ['上海', '杭州', '北京'] })),
}))

const updateMyProfile = vi.fn(async (patch) => ({ id: 'u-1', nickname: patch.nickname }))

vi.mock('@/api/profile', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    updateMyProfile: (...args) => updateMyProfile(...args),
  }
})

import UserCenterProfilePanel from '@/views/usercenter_page/components/UserCenterProfilePanel.vue'
import { buildProfilePatch, toCenterModel } from '@/api/profile'

const TOKEN_KEY = 'offerpilot_token'

/** 后端已按 school_code 映射好的校名；界面必须原样展示且不可编辑 */
const CENTER = {
  profile: {
    nickname: '张三',
    school: '上海财经大学',
    schoolCode: 'SUFE',
    major: '经济统计学',
  },
  notifications: [],
}

async function mountPanel() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/user-center', name: 'user-center', component: { template: '<div />' } },
      { path: '/login', name: 'login', component: { template: '<div />' } },
    ],
  })
  await router.push('/user-center')
  await router.isReady()

  const wrapper = mount(UserCenterProfilePanel, {
    props: { center: CENTER, tab: '资料' },
    global: { plugins: [router] },
  })
  await flushPromises()
  return wrapper
}

async function clickSave(wrapper) {
  const button = wrapper.findAll('button').find((node) => node.text().includes('保存'))
  expect(button).toBeTruthy()
  await button.trigger('click')
  await flushPromises()
}

beforeEach(() => {
  localStorage.clear()
  localStorage.setItem(TOKEN_KEY, 'test-token')
  updateMyProfile.mockClear()
})

describe('资料页学校只读', () => {
  it('不渲染学校输入框，改为只读文本 + 邀请码说明', async () => {
    const wrapper = await mountPanel()

    // 任何输入框都不应携带学校值
    const schoolInput = wrapper
      .findAll('input')
      .find((node) => node.element.value === '上海财经大学')
    expect(schoolInput).toBeUndefined()

    expect(wrapper.find('.panel__readonly-value').text()).toBe('上海财经大学')
    expect(wrapper.text()).toContain('由注册邀请码决定，不可修改')

    wrapper.unmount()
  })

  it('提交载荷不含 school / school_code', async () => {
    const wrapper = await mountPanel()

    await wrapper.findAll('input')[0].setValue('新的昵称')
    await clickSave(wrapper)

    expect(updateMyProfile).toHaveBeenCalledTimes(1)
    const patch = updateMyProfile.mock.calls[0][0]
    expect(patch).toMatchObject({ nickname: '新的昵称' })
    expect(patch).not.toHaveProperty('school')
    expect(patch).not.toHaveProperty('school_code')

    wrapper.unmount()
  })

  it('buildProfilePatch 忽略表单里的 school 字段', () => {
    const patch = buildProfilePatch(
      { nickname: '张三', graduationYear: 2027, school: '旧校名' },
      { nickname: '张三', graduationYear: 2027, school: '奶京奶龙大学' },
    )
    expect(patch).toEqual({})
  })

  it('toCenterModel 按 school_code 映射校名，忽略历史脏值', () => {
    const center = toCenterModel({
      nickname: '李四',
      school_code: 'WHUT',
      school: '奶京奶龙大学',
      target_job_titles: [],
      skills: [],
    })
    expect(center.profile.school).toBe('武汉理工大学')
    expect(center.profile.schoolCode).toBe('WHUT')
  })
})
