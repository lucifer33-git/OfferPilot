/**
 * 轻量 Markdown 渲染（无第三方依赖，公式交给 KaTeX 懒加载渲染）
 * -------------------------------------------------
 * 支持的语法子集：标题、段落、有序/无序列表、代码块、行内代码、加粗、斜体、
 * 链接、引用、分隔线、简单表格，以及数学公式：
 * `$...$` / `\(...\)`（行内）与 `$$...$$` / `\[...\]`（行间）。
 *
 * 安全边界：
 * 1. 输入（公式以外的部分）先整体 HTML 转义，再解析我们自己生成的标签；
 * 2. 原始 HTML 一律不识别；
 * 3. 链接只允许 http/https/mailto，href 使用转义后的值并加 rel/target；
 * 4. 代码块与行内代码内容不参与行内解析，也不提取公式；
 * 5. 公式只以「下标」形式写进 HTML，LaTeX 原文留在返回值里，
 *    由 MarkdownView 在浏览器空闲时交给 KaTeX 渲染，避免源串注入 DOM。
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
// 公式占位符：\uE010 序号 \uE011；转义后的 `$` 用 \uE012 表示
const MATH_TOKEN = /\uE010(\d+)\uE011/g
const MATH_OPEN = '\uE010'
const MATH_CLOSE = '\uE011'
const LITERAL_DOLLAR = '\uE012'
const DISPLAY_TOKEN_LINE = new RegExp(`^\\s*${MATH_OPEN}(\\d+)${MATH_CLOSE}\\s*$`)

function isSafeUrl(escapedUrl) {
  const raw = decodeEntities(escapedUrl).trim()
  return SAFE_PROTOCOL.test(raw)
}

/**
 * 从单段非代码文本中提取公式，替换成占位符。
 * @param {string} text 原始文本（未转义）
 * @param {Array<{tex: string, display: boolean}>} math 收集容器
 */
function extractMath(text, math) {
  const push = (tex, display) => {
    const index = math.push({ tex: tex.trim(), display }) - 1
    return `${MATH_OPEN}${index}${MATH_CLOSE}`
  }

  let output = ''
  let index = 0
  while (index < text.length) {
    const char = text[index]

    // 反斜杠：转义的 $、\(...\)、\[...\]
    if (char === '\\') {
      const next = text[index + 1]
      if (next === '$') {
        output += LITERAL_DOLLAR
        index += 2
        continue
      }
      if (next === '(') {
        const end = text.indexOf('\\)', index + 2)
        if (end !== -1) {
          output += push(text.slice(index + 2, end), false)
          index = end + 2
          continue
        }
      }
      if (next === '[') {
        const end = text.indexOf('\\]', index + 2)
        if (end !== -1) {
          output += push(text.slice(index + 2, end), true)
          index = end + 2
          continue
        }
      }
      output += char + (next ?? '')
      index += 2
      continue
    }

    // 行内代码原样保留，不解析其中的 $ 与反斜杠
    if (char === '`') {
      const end = text.indexOf('`', index + 1)
      if (end !== -1) {
        output += text.slice(index, end + 1)
        index = end + 1
        continue
      }
      output += char
      index += 1
      continue
    }

    if (char === '$') {
      // 行间公式 $$...$$
      if (text[index + 1] === '$') {
        const end = text.indexOf('$$', index + 2)
        if (end !== -1) {
          const tex = text.slice(index + 2, end)
          if (tex.trim()) {
            output += push(tex, true)
            index = end + 2
            continue
          }
        }
      } else {
        // 行内公式 $...$：不跨行，且紧邻定界符处不能是空白（避免把货币金额当公式）
        let cursor = index + 1
        let closed = -1
        while (cursor < text.length) {
          const current = text[cursor]
          if (current === '\n') break
          if (current === '\\') {
            cursor += 2
            continue
          }
          if (current === '$') {
            closed = cursor
            break
          }
          cursor += 1
        }
        if (closed !== -1) {
          const tex = text.slice(index + 1, closed)
          if (tex.trim() && !/^\s/.test(tex) && !/\s$/.test(tex)) {
            output += push(tex, false)
            index = closed + 1
            continue
          }
        }
      }
    }

    output += char
    index += 1
  }
  return output
}

/**
 * 按代码围栏切分，只对非代码区域提取公式。
 * 返回值中的 text 仍是原始文本，只是公式被换成了占位符。
 */
function extractMathOutsideCode(source) {
  const math = []
  const parts = []
  let buffer = []
  let inFence = false

  const flush = () => {
    if (!buffer.length) return
    parts.push(extractMath(buffer.join('\n'), math))
    buffer = []
  }

  for (const line of source.split('\n')) {
    if (/^\s*```/.test(line)) {
      flush()
      parts.push(line)
      inFence = !inFence
      continue
    }
    if (inFence) {
      parts.push(line)
      continue
    }
    buffer.push(line)
  }
  flush()
  return { text: parts.join('\n'), math }
}

function mathHtml(index, math) {
  const item = math[index]
  if (!item) return ''
  const className = item.display ? 'md-math-block' : 'md-math-inline'
  return `<span class="${className}" data-math-index="${index}"></span>`
}

/** 行内解析：输入已转义文本 */
function renderInline(text, math) {
  const slots = []
  const keep = (html) => {
    const index = slots.push(html) - 1
    return `\uE000${index}\uE001`
  }

  let output = text

  // 0. 公式占位符：先固定成元素，避免 LaTeX 里的 * _ \ 被后续规则改写
  output = output.replace(MATH_TOKEN, (_match, index) => keep(mathHtml(Number(index), math)))

  // 1. 行内代码优先，避免其中内容被后续规则改写
  output = output.replace(/`([^`\n]+)`/g, (_match, code) => keep(`<code>${code}</code>`))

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

  output = output.replace(PLACEHOLDER, (_match, index) => slots[Number(index)] || '')
  return output.replace(new RegExp(LITERAL_DOLLAR, 'g'), '$')
}

const BLOCK_START = /^(?:#{1,6}\s+|```|&gt;\s?|(?:[-*+]|\d+\.)\s+|(?:\*\*\*|---|___)$)/

/** 表格分隔行：| --- | :---: | ---: | */
const TABLE_SEPARATOR = /^\s*\|?\s*:?[-]+(?:\s*\|?\s*:?[-]+)+\s*\|?\s*$/

function splitTableRow(line, math) {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '')
  return trimmed.split('|').map((cell) => renderInline(cell.trim(), math))
}

function renderTable(rows, math) {
  if (rows.length < 2) return ''
  const head = splitTableRow(rows[0], math)
  const body = rows.slice(2).map((row) => splitTableRow(row, math))
  const headHtml = `<thead><tr>${head.map((cell) => `<th>${cell}</th>`).join('')}</tr></thead>`
  const bodyHtml = body.length
    ? `<tbody>${body
        .map((cells) => `<tr>${cells.map((cell) => `<td>${cell}</td>`).join('')}</tr>`)
        .join('')}</tbody>`
    : ''
  return `<table>${headHtml}${bodyHtml}</table>`
}

function renderList(items, ordered, math) {
  const tag = ordered ? 'ol' : 'ul'
  return `<${tag}>${items.map((item) => `<li>${renderInline(item, math)}</li>`).join('')}</${tag}>`
}

/**
 * 渲染 Markdown 并返回公式清单。
 * @param {string} source 原始 Markdown 文本
 * @returns {{html: string, math: Array<{tex: string, display: boolean}>}}
 */
export function renderRichText(source) {
  const { text, math } = extractMathOutsideCode(String(source ?? ''))
  const escaped = escapeHtml(text).replace(/\r\n?/g, '\n')
  const lines = escaped.split('\n')
  const blocks = []
  let index = 0

  while (index < lines.length) {
    const line = lines[index]

    if (!line.trim()) {
      index += 1
      continue
    }

    // 独占一行的行间公式
    const displayMath = DISPLAY_TOKEN_LINE.exec(line)
    if (displayMath && math[Number(displayMath[1])]?.display) {
      blocks.push(
        `<div class="md-math-display" data-math-index="${Number(displayMath[1])}"></div>`,
      )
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
      blocks.push(`<h${level}>${renderInline(heading[2], math)}</h${level}>`)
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
      blocks.push(`<blockquote>${renderInline(quote.join(' '), math)}</blockquote>`)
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
      blocks.push(renderTable(rows, math))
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
      blocks.push(renderList(items, isOrdered, math))
      continue
    }

    // 段落：收集到空行、下一个块级语法或独占一行的行间公式
    const paragraph = []
    while (index < lines.length) {
      const current = lines[index]
      if (!current.trim() || BLOCK_START.test(current) || DISPLAY_TOKEN_LINE.test(current)) {
        break
      }
      paragraph.push(current.trim())
      index += 1
    }
    // 防止空段落死循环（极端输入以块级符号开头但未命中分支）
    if (!paragraph.length) {
      paragraph.push(line.trim())
      index += 1
    }
    blocks.push(`<p>${renderInline(paragraph.join(' '), math)}</p>`)
  }

  return { html: blocks.join('\n'), math }
}

/**
 * 渲染 Markdown 为 HTML（公式为占位元素，需由 MarkdownView 补渲染）。
 * @param {string} source 原始 Markdown 文本
 * @returns {string} 安全 HTML
 */
export function renderMarkdown(source) {
  return renderRichText(source).html
}

export default renderMarkdown
