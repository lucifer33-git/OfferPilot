/**
 * 个人资料 · 城市预校验回归
 * -------------------------------------------------
 * 覆盖问题：城市字段此前是自由输入，存量值可能不在 724 条白名单里
 * （如「全国」）。旧逻辑在保存时会无条件校验城市，导致这类用户
 * 只改昵称也无法保存。修复后：城市未改动则跳过本地校验并原样提交，
 * 只有用户真的改了城市才校验。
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

const TOKEN_KEY = 'offerpilot_token'

/** 存量城市取白名单外的历史自由文本，模拟本次改动前的数据 */
const CENTER = {
  profile: {
    nickname: '张三',
    city: '全国',
    school: '上海财经大学',
    major: '经济统计学',
  },
  notifications: [],
}

async function mountPanel() {
  // 资料面板内新增了「账号安全」子组件，它依赖 vue-router 注入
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

/** 模板里的可输入项顺序：昵称、真实姓名、专业、学历、毕业年份、城市、目标岗位 */
const CITY_INPUT_INDEX = 5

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

describe('资料保存的城市预校验', () => {
  it('存量非白名单城市 + 只改昵称：跳过城市校验并正常保存', async () => {
    const wrapper = await mountPanel()

    await wrapper.findAll('input')[0].setValue('新的昵称')
    await clickSave(wrapper)

    expect(updateMyProfile).toHaveBeenCalledTimes(1)
    const patch = updateMyProfile.mock.calls[0][0]
    expect(patch).toMatchObject({ nickname: '新的昵称' })
    // 城市未改动时不应进入 PATCH，更不应被本地校验拦下
    expect(patch).not.toHaveProperty('city')
    expect(wrapper.find('.panel__error').exists()).toBe(false)

    wrapper.unmount()
  })

  it('用户主动改成非法城市：仍然拦截，不发起保存请求', async () => {
    const wrapper = await mountPanel()

    await wrapper.findAll('input')[0].setValue('新的昵称')
    await wrapper.findAll('input')[CITY_INPUT_INDEX].setValue('火星')
    await clickSave(wrapper)

    expect(updateMyProfile).not.toHaveBeenCalled()
    expect(wrapper.find('.panel__error').text()).toContain('有效的中国城市')

    wrapper.unmount()
  })

  it('用户改成白名单内城市：归一化后随 PATCH 提交', async () => {
    const wrapper = await mountPanel()

    await wrapper.findAll('input')[CITY_INPUT_INDEX].setValue('杭州市')
    await clickSave(wrapper)

    expect(updateMyProfile).toHaveBeenCalledTimes(1)
    expect(updateMyProfile.mock.calls[0][0].city).toBe('杭州')

    wrapper.unmount()
  })
})
