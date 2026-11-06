/**
 * 轻量 Markdown 渲染（无第三方依赖）
 * -------------------------------------------------
 * 只支持学习资源正文实际用到的语法子集：
 * 标题、段落、有序/无序列表、代码块、行内代码、加粗、斜体、
 * 链接、引用、分隔线、简单表格。
 *
 * 安全边界：
 * 1. 输入先整体 HTML 转义，再解析我们自己生成的标签；
 * 2. 原始 HTML 一律不识别；
 * 3. 链接只允许 http/https/mailto，href 使用转义后的值并加 rel/target；
 * 4. 代码块内容不参与行内解析。
 */

const ESCAPE_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
}

export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ESCAPE_MAP[char])
}

/** 还原实体，仅用于协议判断，不用于输出 */
function decodeEntities(value) {
  return value
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
}

const SAFE_PROTOCOL = /^(?:https?:|mailto:)/i
// 使用 Unicode 私用区字符作为占位符边界，避免与正文冲突，也不是控制字符
const PLACEHOLDER = /\uE000(\d+)\uE001/g

function isSafeUrl(escapedUrl) {
  const raw = decodeEntities(escapedUrl).trim()
  return SAFE_PROTOCOL.test(raw)
}

/** 行内解析：输入已转义文本 */
function renderInline(text) {
  const slots = []
  const keep = (html) => {
    const index = slots.push(html) - 1
    return `\uE000${index}\uE001`
  }

  // 1. 行内代码优先，避免其中内容被后续规则改写
  let output = text.replace(/`([^`\n]+)`/g, (_match, code) => keep(`<code>${code}</code>`))

  // 2. 链接：[text](url)
  output = output.replace(/\[([^\]\n]+)\]\(([^)\s]+)\)/g, (match, label, url) => {
    if (!isSafeUrl(url)) return match
    const href = url.trim()
    return keep(
      `<a href="${href}" target="_blank" rel="noopener noreferrer">${label}</a>`,
    )
  })

  // 3. 裸链接（文档「参考链接」多为直接写 URL）
  output = output.replace(/(^|[\s（(])(https?:\/\/[^\s<）)]+)/gi, (match, prefix, url) => {
    return `${prefix}${keep(`<a href="${url}" target="_blank" rel="noopener noreferrer">${url}</a>`)}`
  })

  // 4. 加粗 / 斜体
  output = output.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')
  output = output.replace(/\*([^*\n]+)\*/g, '<em>$1</em>')

  return output.replace(PLACEHOLDER, (_match, index) => slots[Number(index)] || '')
}

const BLOCK_START = /^(?:#{1,6}\s+|```|&gt;\s?|(?:[-*+]|\d+\.)\s+|(?:\*\*\*|---|___)$)/

/** 表格分隔行：| --- | :---: | ---: | */
const TABLE_SEPARATOR = /^\s*\|?\s*:?[-]+(?:\s*\|?\s*:?[-]+)+\s*\|?\s*$/

function splitTableRow(line) {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '')
  return trimmed.split('|').map((cell) => renderInline(cell.trim()))
}

function renderTable(rows) {
  if (rows.length < 2) return ''
  const head = splitTableRow(rows[0])
  const body = rows.slice(2).map((row) => splitTableRow(row))
  const headHtml = `<thead><tr>${head.map((cell) => `<th>${cell}</th>`).join('')}</tr></thead>`
  const bodyHtml = body.length
    ? `<tbody>${body
        .map((cells) => `<tr>${cells.map((cell) => `<td>${cell}</td>`).join('')}</tr>`)
        .join('')}</tbody>`
    : ''
  return `<table>${headHtml}${bodyHtml}</table>`
}

function renderList(items, ordered) {
  const tag = ordered ? 'ol' : 'ul'
  return `<${tag}>${items.map((item) => `<li>${renderInline(item)}</li>`).join('')}</${tag}>`
}

/**
 * 渲染 Markdown 为 HTML。
 * @param {string} source 原始 Markdown 文本
 * @returns {string} 安全 HTML
 */
export function renderMarkdown(source) {
  const escaped = escapeHtml(source).replace(/\r\n?/g, '\n')
  const lines = escaped.split('\n')
  const blocks = []
  let index = 0

  while (index < lines.length) {
    const line = lines[index]

    if (!line.trim()) {
      index += 1
      continue
    }

    // 代码块
    if (line.startsWith('```')) {
      const language = line.slice(3).trim().replace(/[^a-z0-9_-]/gi, '')
      const code = []
      index += 1
      while (index < lines.length && !lines[index].startsWith('```')) {
        code.push(lines[index])
        index += 1
      }
      if (index < lines.length) index += 1
      const classAttr = language ? ` class="language-${language}"` : ''
      blocks.push(`<pre class="md-code"><code${classAttr}>${code.join('\n')}</code></pre>`)
      continue
    }

    // 标题
    const heading = /^(#{1,6})\s+(.*)$/.exec(line)
    if (heading) {
      const level = heading[1].length
      blocks.push(`<h${level}>${renderInline(heading[2])}</h${level}>`)
      index += 1
      continue
    }

    // 分隔线
    if (/^(?:\*\*\*|---|___)$/.test(line.trim())) {
      blocks.push('<hr />')
      index += 1
      continue
    }

    // 引用
    if (/^&gt;\s?/.test(line)) {
      const quote = []
      while (index < lines.length && /^&gt;\s?/.test(lines[index])) {
        quote.push(lines[index].replace(/^&gt;\s?/, ''))
        index += 1
      }
      blocks.push(`<blockquote>${renderInline(quote.join(' '))}</blockquote>`)
      continue
    }

    // 表格
    if (line.includes('|') && index + 1 < lines.length && TABLE_SEPARATOR.test(lines[index + 1])) {
      const rows = [line, lines[index + 1]]
      index += 2
      while (index < lines.length && lines[index].includes('|') && lines[index].trim()) {
        rows.push(lines[index])
        index += 1
      }
      blocks.push(renderTable(rows))
      continue
    }

    // 有序 / 无序列表
    const unordered = /^[-*+]\s+(.*)$/.exec(line)
    const ordered = /^\d+\.\s+(.*)$/.exec(line)
    if (unordered || ordered) {
      const isOrdered = Boolean(ordered)
      const items = []
      const matcher = isOrdered ? /^\d+\.\s+(.*)$/ : /^[-*+]\s+(.*)$/
      while (index < lines.length) {
        const item = matcher.exec(lines[index])
        if (!item) break
        items.push(item[1])
        index += 1
      }
      blocks.push(renderList(items, isOrdered))
      continue
    }

    // 段落：收集到空行或下一个块级语法
    const paragraph = []
    while (index < lines.length) {
      const current = lines[index]
      if (!current.trim() || BLOCK_START.test(current)) break
      paragraph.push(current.trim())
      index += 1
    }
    // 防止空段落死循环（极端输入以块级符号开头但未命中分支）
    if (!paragraph.length) {
      paragraph.push(line.trim())
      index += 1
    }
    blocks.push(`<p>${renderInline(paragraph.join(' '))}</p>`)
  }

  return blocks.join('\n')
}

export default renderMarkdown
