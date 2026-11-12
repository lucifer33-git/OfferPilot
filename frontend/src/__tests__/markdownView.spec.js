import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

import MarkdownView from '@/components/common/MarkdownView.vue'

describe('MarkdownView', () => {
  it('先输出安全 HTML，再异步把公式占位替换成 KaTeX', async () => {
    const wrapper = mount(MarkdownView, { props: { source: '行内 $x^2$ 与 **加粗**' } })

    expect(wrapper.find('strong').text()).toBe('加粗')
    expect(wrapper.find('[data-math-index]').exists()).toBe(true)

    await vi.waitFor(() => {
      expect(wrapper.find('.katex').exists()).toBe(true)
    })
    expect(wrapper.find('[data-math-index]').attributes('data-math-index')).toBe('0')
  })

  it('dense 模式附加紧凑样式类，不改变渲染结果', () => {
    const wrapper = mount(MarkdownView, { props: { source: '- 要点', dense: true } })

    expect(wrapper.classes()).toContain('markdown-view--dense')
    expect(wrapper.find('li').text()).toBe('要点')
  })

  it('没有公式时不加载 KaTeX', () => {
    const wrapper = mount(MarkdownView, { props: { source: '普通段落' } })

    expect(wrapper.find('[data-math-index]').exists()).toBe(false)
    expect(wrapper.find('.katex').exists()).toBe(false)
  })
})
