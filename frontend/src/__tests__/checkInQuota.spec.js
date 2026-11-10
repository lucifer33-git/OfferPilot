/**
 * 签到状态持久化回归
 * -------------------------------------------------
 * 修复前：`QuotaCard` 用组件内 `ref(false)`，刷新后按钮回到「签到领额度」。
 * 修复后：
 * 1. 个人中心接口的 `checked_in_today` → `center.quota.checkedInToday`，
 *    组件初始渲染即为「今日已签到」且禁用；
 * 2. 同日重复签到 `already_checked_in=true` 且 `granted=0`。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

const { checkInQuota } = vi.hoisted(() => ({ checkInQuota: vi.fn() }))

vi.mock('@/api/quota', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, checkInQuota: (...args) => checkInQuota(...args) }
})

import { normalizeCheckIn } from '@/api/quota'
import { toCenterModel } from '@/api/profile'
import { clearToken, setSession } from '@/composables/useAuth'
import QuotaCard from '@/views/usercenter_page/components/QuotaCard.vue'

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div />' } },
      { path: '/login', name: 'login', component: { template: '<div />' } },
    ],
  })
}

async function mountCard(quota) {
  const router = makeRouter()
  await router.push('/')
  await router.isReady()
  return mount(QuotaCard, {
    props: { quota },
    global: { plugins: [router] },
  })
}

beforeEach(() => {
  localStorage.clear()
  clearToken()
  setSession('test-token', { nickname: '签到用户', role: 'USER' }, 'refresh-token', 3600)
  checkInQuota.mockReset()
})

describe('个人中心今日签到状态', () => {
  it('GET /users/me 的 checked_in_today 映射为 quota.checkedInToday', () => {
    expect(toCenterModel({ nickname: '张三', checked_in_today: false }).quota.checkedInToday).toBe(
      false,
    )
    expect(toCenterModel({ nickname: '张三', checked_in_today: true }).quota.checkedInToday).toBe(
      true,
    )
  })

  it('刷新/重新挂载后，接口已签到则按钮为「今日已签到」且禁用', async () => {
    const wrapper = await mountCard({ remaining: 8, checkedInToday: true })

    const button = wrapper.find('.quota__checkin button')
    expect(button.text()).toContain('今日已签到')
    expect(button.attributes('disabled')).toBeDefined()
  })

  it('签到成功后立即切换为「今日已签到」并禁用', async () => {
    checkInQuota.mockResolvedValue({
      alreadyCheckedIn: false,
      granted: 3,
      quotaRemaining: 8,
      capped: false,
    })
    const wrapper = await mountCard({ remaining: 5, checkedInToday: false })

    const button = wrapper.find('.quota__checkin button')
    expect(button.text()).toContain('签到领额度')
    expect(button.attributes('disabled')).toBeUndefined()

    await button.trigger('click')
    await flushPromises()

    const after = wrapper.find('.quota__checkin button')
    expect(after.text()).toContain('今日已签到')
    expect(after.attributes('disabled')).toBeDefined()
    expect(wrapper.emitted('checked-in')?.[0]?.[0]).toMatchObject({ quotaRemaining: 8 })
  })

  it('同日重复签到：already_checked_in=true 且 granted=0', () => {
    const result = normalizeCheckIn({
      check_in_id: 'c-1',
      check_in_date: '2026-11-10',
      already_checked_in: true,
      granted: 0,
      quota_before: 8,
      quota_remaining: 8,
    })
    expect(result.alreadyCheckedIn).toBe(true)
    expect(result.granted).toBe(0)
  })
})
