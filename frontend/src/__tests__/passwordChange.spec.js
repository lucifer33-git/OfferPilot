/**
 * 修改密码回归
 * -------------------------------------------------
 * 覆盖：
 * 1. 三类错误文案必须区分：原密码错误 / 新旧相同 / 强度不足；
 * 2. 提交成功后清本地令牌并跳转登录页（后端已吊销全部会话）；
 * 3. 请求体只提交 old_password / new_password，成功响应读取 revoked_sessions。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

const { changeMyPassword } = vi.hoisted(() => ({ changeMyPassword: vi.fn() }))

vi.mock('@/api/account', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, changeMyPassword: (...args) => changeMyPassword(...args) }
})

import { PASSWORD_SAME_AS_OLD_MESSAGE, describePasswordError } from '@/api/account'
import { clearToken, setSession } from '@/composables/useAuth'
import AccountSecurityPanel from '@/views/usercenter_page/components/AccountSecurityPanel.vue'

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/user-center', name: 'user-center', component: { template: '<div />' } },
      { path: '/login', name: 'login', component: { template: '<div />' } },
    ],
  })
}

async function mountPanel() {
  const router = makeRouter()
  await router.push('/user-center')
  await router.isReady()
  const wrapper = mount(AccountSecurityPanel, {
    global: { plugins: [router] },
  })
  return { router, wrapper }
}

async function fillForm(wrapper, { oldPassword, newPassword, confirmPassword }) {
  const inputs = wrapper.findAll('input')
  await inputs[0].setValue(oldPassword)
  await inputs[1].setValue(newPassword)
  await inputs[2].setValue(confirmPassword)
}

function clickSubmit(wrapper) {
  const button = wrapper.findAll('button').find((node) => node.text().includes('修改密码'))
  expect(button).toBeTruthy()
  return button.trigger('click')
}

beforeEach(() => {
  localStorage.clear()
  clearToken()
  changeMyPassword.mockReset()
  changeMyPassword.mockResolvedValue(2)
  setSession('access-token', { nickname: '改密用户', role: 'USER' }, 'refresh-token', 3600)
})

describe('密码修改错误文案', () => {
  it('原密码错误单独提示', () => {
    expect(describePasswordError({ code: 30017, message: '原密码不正确' })).toContain(
      '旧密码不正确',
    )
  })

  it('新密码强度不足单独提示', () => {
    expect(describePasswordError({ code: 30004, message: '密码不符合安全策略' })).toContain(
      '8–64 位',
    )
  })

  it('新旧密码相同按错误码单独提示，不依赖文案字符串', () => {
    expect(describePasswordError({ code: 30018, message: '任意后端文案' })).toBe(
      PASSWORD_SAME_AS_OLD_MESSAGE,
    )
  })

  it('未知错误回落通用文案，便于重试', () => {
    expect(describePasswordError({ code: 0, message: '' })).toBe('密码修改失败，请稍后重试')
  })
})

describe('修改密码表单', () => {
  it('提交成功：清本地令牌并跳转登录页', async () => {
    const { router, wrapper } = await mountPanel()

    await fillForm(wrapper, {
      oldPassword: 'OldPass123',
      newPassword: 'NewPass456',
      confirmPassword: 'NewPass456',
    })
    await clickSubmit(wrapper)
    await flushPromises()

    expect(changeMyPassword).toHaveBeenCalledWith({
      oldPassword: 'OldPass123',
      newPassword: 'NewPass456',
    })
    expect(localStorage.getItem('offerpilot_token')).toBeNull()
    expect(router.currentRoute.value.name).toBe('login')

    wrapper.unmount()
  })

  it('两次输入不一致时本地拦截，不发起请求', async () => {
    const { wrapper } = await mountPanel()

    await fillForm(wrapper, {
      oldPassword: 'OldPass123',
      newPassword: 'NewPass456',
      confirmPassword: 'NewPass789',
    })
    await clickSubmit(wrapper)
    await flushPromises()
    // Element Plus 的错误提示对 validateState 做了 100ms 防抖
    await new Promise((resolve) => setTimeout(resolve, 120))
    await nextTick()

    expect(changeMyPassword).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('两次输入的新密码不一致')

    wrapper.unmount()
  })

  it('接口失败展示可读原因并允许重试', async () => {
    changeMyPassword.mockRejectedValue({ code: 30017, message: '原密码不正确' })
    const { router, wrapper } = await mountPanel()

    await fillForm(wrapper, {
      oldPassword: 'WrongPass1',
      newPassword: 'NewPass456',
      confirmPassword: 'NewPass456',
    })
    await clickSubmit(wrapper)
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('user-center')
    expect(localStorage.getItem('offerpilot_token')).toBe('access-token')
    expect(wrapper.find('.panel__error').text()).toContain('旧密码不正确')

    const button = wrapper.findAll('button').find((node) => node.text().includes('修改密码'))
    expect(button.attributes('disabled')).toBeUndefined()

    wrapper.unmount()
  })
})
