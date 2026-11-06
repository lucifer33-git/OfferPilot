import { describe, it, expect } from 'vitest'

import { escapeHtml, renderMarkdown } from '../utils/markdown'

describe('markdown 渲染安全', () => {
  it('转义原始 HTML，不执行脚本或属性注入', () => {
    const html = renderMarkdown('<script>alert(1)</script>\n\n<img src=x onerror=alert(1)>')

    expect(html).not.toContain('<script>')
    expect(html).not.toContain('<img')
    expect(html).toContain('&lt;script&gt;')
    expect(html).toContain('&lt;img')
  })

  it('拒绝 javascript: 协议链接，只保留文本', () => {
    const html = renderMarkdown('[点我](javascript:alert(1))')

    expect(html).not.toContain('href="javascript:')
    expect(html).toContain('[点我](javascript:alert(1))')
  })

  it('允许 http/https 链接并补 noopener', () => {
    const html = renderMarkdown('[文档](https://example.com/a?b=1&c=2)')

    expect(html).toContain('href="https://example.com/a?b=1&amp;c=2"')
    expect(html).toContain('rel="noopener noreferrer"')
  })

  it('代码块内容不会被当作标签或链接解析', () => {
    const html = renderMarkdown('```js\nconst x = "<b>hi</b>"\n```')

    expect(html).toContain('<pre class="md-code"><code class="language-js">')
    expect(html).toContain('&lt;b&gt;hi&lt;/b&gt;')
    expect(html).not.toContain('<b>')
  })

  it('渲染标题、列表、表格与加粗', () => {
    const html = renderMarkdown(
      ['## 标题', '', '- 第一项', '- **第二项**', '', '| 名称 | 数量 |', '| --- | --- |', '| A | 1 |'].join('\n'),
    )

    expect(html).toContain('<h2>标题</h2>')
    expect(html).toContain('<li>第一项</li>')
    expect(html).toContain('<li><strong>第二项</strong></li>')
    expect(html).toContain('<table>')
    expect(html).toContain('<td>A</td>')
  })
})

describe('escapeHtml', () => {
  it('转义五个危险字符', () => {
    expect(escapeHtml(`&<>"'`)).toBe('&amp;&lt;&gt;&quot;&#39;')
  })
})
