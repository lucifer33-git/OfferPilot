/**
 * 退出登录跳转回归
 * -------------------------------------------------
 * 修复前：退出后只清本地态，路由仍停留在受保护页面。
 * 修复后：清本地态 → 异步吊销 refresh → `router.replace({ name: 'login' })`；
 * 即使吊销请求一直不返回（断网/后端不可用），也能立即落到登录页。
 */
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

const { logoutWithServer } = vi.hoisted(() => ({ logoutWithServer: vi.fn() }))

vi.mock('@/api/auth', () => ({ logoutWithServer }))

import { clearToken, setSession } from '@/composables/useAuth'

let AppToolbar

beforeAll(async () => {
  // jsdom 没有 matchMedia，主题模块在导入时就会读取
  window.matchMedia = () => ({ matches: false })
  AppToolbar = (await import('@/components/shell/AppToolbar.vue')).default
})

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<div />' } },
      { path: '/community', name: 'community', component: { template: '<div />' } },
      { path: '/login', name: 'login', component: { template: '<div />' } },
      { path: '/join-us', name: 'join-us', component: { template: '<div />' } },
      { path: '/user-center', name: 'user-center', component: { template: '<div />' } },
    ],
  })
}

async function mountToolbar() {
  const router = makeRouter()
  await router.push('/community')
  await router.isReady()
  const wrapper = mount(AppToolbar, {
    props: { sidebarCollapsed: false, inspectorOpen: false },
    global: {
      plugins: [router],
      stubs: {
        ElTooltip: true,
        ElDropdown: true,
        ElDropdownMenu: true,
        ElDropdownItem: true,
      },
    },
  })
  return { router, wrapper }
}

function invokeLogout(wrapper) {
  const setupState = wrapper.vm.$?.setupState || {}
  const logout = wrapper.vm.handleLogout || setupState.handleLogout
  expect(typeof logout).toBe('function')
  logout()
}

beforeEach(() => {
  localStorage.clear()
  clearToken()
  logoutWithServer.mockReset()
  logoutWithServer.mockResolvedValue(undefined)
  setSession('access-token', { nickname: '退出用户', role: 'USER' }, 'refresh-token', 3600)
})

describe('退出登录', () => {
  it('正常退出：清本地态、吊销 refresh，并 replace 到 login', async () => {
    const { router, wrapper } = await mountToolbar()

    invokeLogout(wrapper)
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('login')
    expect(localStorage.getItem('offerpilot_token')).toBeNull()
    expect(localStorage.getItem('offerpilot_refresh_token')).toBeNull()
    expect(logoutWithServer).toHaveBeenCalledWith('refresh-token')
  })

  it('断网/后端不可用（吊销请求悬挂）也能立即落到 login', async () => {
    // 模拟请求永远不返回：退出流程不能等待吊销结果
    logoutWithServer.mockReturnValue(new Promise(() => {}))
    const { router, wrapper } = await mountToolbar()

    invokeLogout(wrapper)
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('login')
    expect(localStorage.getItem('offerpilot_token')).toBeNull()
  })
})
