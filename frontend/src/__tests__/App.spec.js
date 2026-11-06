import { describe, it, expect } from 'vitest'

import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent } from 'vue'
import App from '../App.vue'

// 用一个与业务无关的桩组件验证 App 是否正确渲染匹配路由
const RouteStub = defineComponent({
  template: '<div>路由渲染占位</div>',
})

describe('App', () => {
  it('renders the matched route', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/', component: RouteStub }],
    })
    await router.push('/')
    await router.isReady()

    const wrapper = mount(App, {
      global: { plugins: [router] },
    })

    expect(wrapper.text()).toContain('路由渲染占位')
  })
})
