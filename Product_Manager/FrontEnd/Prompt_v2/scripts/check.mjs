#!/usr/bin/env node
/**
 * FrontEnd 设计包 v2 · 静态检查脚本
 *
 * 作用：只检查 gates.md 里「能静态判断」的那部分 FLOOR / REFLEX 规则。
 * 它不是完整验收工具——脚本没报错，不代表设计通过；审美和渲染问题仍要人工/冷审。
 *
 * 用法：
 *   node FrontEnd/Prompt_v2/scripts/check.mjs <文件或目录> [--json]
 *
 * 退出码：
 *   0 = 没有 FLOOR 问题（可能有 WARN）
 *   1 = 存在 FLOOR 问题
 *   2 = 参数错误或路径不存在
 *
 * 依赖：仅 Node.js 18+，无第三方包。
 */

import fs from 'node:fs'
import path from 'node:path'

// 只扫描这些前端文件类型
const EXTENSIONS = new Set(['.vue', '.html', '.htm', '.css', '.scss', '.less'])

// 不扫描这些目录
const IGNORED_DIRS = new Set([
  'node_modules',
  'dist',
  'build',
  '.git',
  '.tmp',
  '.trae-html-share-packages',
  'coverage',
])

/**
 * 把注释替换成等长空白，保留换行和字符位置。
 * 这样注释里的 "transition: all" 不会误报，同时行号仍然准确。
 */
function blankComments(source) {
  return source
    // CSS 块注释
    .replace(/\/\*[\s\S]*?\*\//g, (match) => match.replace(/[^\n]/g, ' '))
    // HTML 注释
    .replace(/<!--[\s\S]*?-->/g, (match) => match.replace(/[^\n]/g, ' '))
    // JS 单行注释：排除 http:// 这类协议中的双斜杠
    .replace(/(^|[^:])\/\/[^\n]*/g, (match, prefix) => {
      return prefix + ' '.repeat(match.length - prefix.length)
    })
}

/** 计算某个字符下标所在的行号（从 1 开始） */
function lineOf(source, index) {
  let line = 1
  for (let i = 0; i < index; i += 1) {
    if (source[i] === '\n') line += 1
  }
  return line
}

/** 逐行规则：正则匹配到就报 */
const LINE_RULES = [
  {
    id: 'M1',
    tier: 'FLOOR',
    pattern: /transition\s*:\s*all\b/gi,
    message: 'transition: all —— 明确列出要动的属性，只动 transform / opacity',
  },
  {
    id: 'M2',
    tier: 'FLOOR',
    pattern: /transition\s*:[^;}]*?(?<![\w-])(width|height|top|left|margin|padding)(?![\w-])/gi,
    message: '对布局属性做动画 —— 改用 transform / opacity（height 展开可用 grid-template-rows）',
  },
  {
    id: 'C1',
    tier: 'FLOOR',
    pattern: /background-clip\s*:\s*text/gi,
    message: '渐变字（background-clip: text）—— 改用实色字',
  },
  {
    id: 'S6',
    tier: 'FLOOR',
    pattern: /\b100vw\b/gi,
    message: '100vw 宽度 —— 会引入横向滚动，改用 100%',
  },
  {
    id: 'S13',
    tier: 'FLOOR',
    pattern: /(?<![\w-])height\s*:\s*100vh\b/gi,
    message: 'height: 100vh —— 移动端地址栏会跳动，改用 100dvh / 100svh',
  },
  {
    id: 'X2',
    tier: 'FLOOR',
    pattern: /\b(Lorem ipsum|Jane Doe|Acme|Nexus)\b|张三科技|李四公司/gi,
    message: '占位人名/公司名 —— 改用显式占位符 {{...}}，并说明需要真实素材',
  },
  {
    id: 'A1',
    tier: 'FLOOR',
    pattern: /<img\b(?![^>]*\balt\s*=)[^>]*>/gi,
    message: '<img> 缺少 alt —— 信息图写清内容，纯装饰写 alt=""',
  },
  {
    id: 'M9',
    tier: 'FLOOR',
    pattern: /<video\b(?=[^>]*\bautoplay\b)(?![^>]*\bmuted\b)[^>]*>/gi,
    message: '视频 autoplay 但没有 muted —— 浏览器会拦截，也可能突然出声',
  },
  {
    id: 'C3',
    tier: 'WARN',
    pattern: /(?<![\w-])(#000000|#000|#ffffff|#fff)(?![\w-])/gi,
    message: '纯黑/纯白直接当颜色 —— 若在 token 定义内可忽略，否则向主色带一点彩度',
  },
  {
    id: 'C7',
    tier: 'WARN',
    pattern: /#409eff/gi,
    message: 'Element Plus 默认蓝 #409EFF —— 不要直接当品牌主色',
  },
  {
    id: 'C9',
    tier: 'WARN',
    pattern: /box-shadow\s*:[^;}]*(rgba?\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\.[4-9]|#000000)/gi,
    message: '浓黑投影 —— 阴影透明度降到 0.12 以内，或改用细描边',
  },
  {
    id: 'S1',
    tier: 'WARN',
    pattern: /grid-template-columns\s*:\s*(repeat\(\s*3\s*,\s*(minmax\([^)]*\)|1fr)\s*\)|1fr\s+1fr\s+1fr)/gi,
    message: '三等分等宽网格 —— 警惕「三张一样宽的图标卡」，除非内容真的等价',
  },
  {
    id: 'X3',
    tier: 'WARN',
    pattern: /赋能|闭环|颠覆|极致|无缝|世界级|行业领先|为现代团队打造/gi,
    message: '空话套话 —— 说清楚产品具体做什么，用产品自己的名词',
  },
]

/** 文件级规则：整文件判断一次 */
const FILE_RULES = [
  {
    id: 'M6',
    tier: 'WARN',
    when: (src) =>
      /(transition|animation)\s*:|@keyframes/i.test(src) &&
      !/prefers-reduced-motion/i.test(src),
    message:
      '有动效但本文件没有 prefers-reduced-motion 兜底 —— 若全局样式已统一兜底可忽略',
  },
  {
    id: 'K9',
    tier: 'WARN',
    when: (src) =>
      /outline\s*:\s*(none|0)\b/i.test(src) && !/:focus-visible/i.test(src),
    message:
      'outline: none 但没有 :focus-visible —— 键盘用户会失去焦点提示',
  },
  {
    id: 'K2',
    tier: 'WARN',
    when: (src) =>
      /(提交成功|已发送|已加入|报名成功|预约成功)/.test(src) &&
      !/(fetch|axios|request|api\.|\/api\/|http)/i.test(src),
    message:
      '页面出现成功提示但没看到请求 —— 警惕「假提交」，表单未接后端时不要显示成功',
  },
]

/** 检查一个文件，返回问题数组 */
function checkSource(file, rawSource) {
  const source = blankComments(rawSource)
  const issues = []

  // 1. 逐行规则
  for (const rule of LINE_RULES) {
    const regex = new RegExp(rule.pattern.source, rule.pattern.flags)
    let match
    while ((match = regex.exec(source)) !== null) {
      issues.push({
        file,
        line: lineOf(source, match.index),
        id: rule.id,
        tier: rule.tier,
        message: rule.message,
      })
      // 防止零宽匹配导致死循环
      if (match.index === regex.lastIndex) regex.lastIndex += 1
    }
  }

  // 2. 渐变检测：同一段 linear-gradient 里同时出现紫色和蓝色
  const purple = /#(8b5cf6|7c3aed|a855f7|667eea|764ba2|9333ea|c026d3|d946ef|a78bfa)/i
  const blue = /#(3b82f6|2563eb|0ea5e9|06b6d4|22d3ee|60a5fa|1d4ed8)/i
  for (const match of source.matchAll(/linear-gradient\(([^)]*)\)/gi)) {
    if (purple.test(match[1]) && blue.test(match[1])) {
      issues.push({
        file,
        line: lineOf(source, match.index),
        id: 'C1',
        tier: 'FLOOR',
        message: '紫蓝渐变 —— 最容易被认出的 AI 生成风格，改成一个主色实色底',
      })
    }
  }

  // 3. 回弹缓动：cubic-bezier 的 y 控制点超过 1，通常意味着过冲
  for (const match of source.matchAll(/cubic-bezier\(([^)]*)\)/gi)) {
    const numbers = match[1]
      .split(',')
      .map((item) => Number.parseFloat(item.trim()))
      .filter((item) => Number.isFinite(item))
    // cubic-bezier(x1, y1, x2, y2)，y1 / y2 超过 1 会产生过冲
    if (numbers.length === 4 && (numbers[1] > 1.05 || numbers[3] > 1.05)) {
      issues.push({
        file,
        line: lineOf(source, match.index),
        id: 'M3',
        tier: 'WARN',
        message: '回弹/过冲缓动 —— UI 状态切换建议用指数缓出，除非产品明确需要趣味感',
      })
    }
  }

  // 4. 文件级规则
  for (const rule of FILE_RULES) {
    if (rule.when(source)) {
      issues.push({
        file,
        line: 1,
        id: rule.id,
        tier: rule.tier,
        message: rule.message,
      })
    }
  }

  return issues
}

/** 递归收集目标文件 */
function collectFiles(target) {
  const stat = fs.statSync(target)
  if (stat.isFile()) {
    return EXTENSIONS.has(path.extname(target).toLowerCase()) ? [target] : []
  }

  const files = []
  for (const entry of fs.readdirSync(target, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (IGNORED_DIRS.has(entry.name)) continue
      files.push(...collectFiles(path.join(target, entry.name)))
    } else if (entry.isFile()) {
      if (EXTENSIONS.has(path.extname(entry.name).toLowerCase())) {
        files.push(path.join(target, entry.name))
      }
    }
  }
  return files
}

/** 主流程 */
function main() {
  const args = process.argv.slice(2)
  const jsonMode = args.includes('--json')
  const targets = args.filter((arg) => !arg.startsWith('--'))

  if (targets.length === 0) {
    console.error('用法：node FrontEnd/Prompt_v2/scripts/check.mjs <文件或目录> [--json]')
    process.exit(2)
  }

  const files = []
  for (const target of targets) {
    const resolved = path.resolve(process.cwd(), target)
    if (!fs.existsSync(resolved)) {
      console.error(`路径不存在：${resolved}`)
      process.exit(2)
    }
    files.push(...collectFiles(resolved))
  }

  const allIssues = []
  for (const file of files) {
    let source = ''
    try {
      source = fs.readFileSync(file, 'utf8')
    } catch (error) {
      console.error(`读取失败：${file}（${error.message}）`)
      continue
    }
    allIssues.push(...checkSource(file, source))
  }

  // 按文件、行号排序，输出更稳定
  allIssues.sort((a, b) => {
    if (a.file !== b.file) return a.file.localeCompare(b.file)
    if (a.line !== b.line) return a.line - b.line
    return a.id.localeCompare(b.id)
  })

  const failCount = allIssues.filter((item) => item.tier === 'FLOOR').length
  const warnCount = allIssues.filter((item) => item.tier === 'WARN').length

  if (jsonMode) {
    // JSON 模式：stdout 只放数据，摘要放 stderr，方便管道处理
    console.log(JSON.stringify({ files: files.length, failCount, warnCount, issues: allIssues }, null, 2))
    console.error(`扫描 ${files.length} 个文件：FLOOR ${failCount}，WARN ${warnCount}`)
  } else {
    for (const item of allIssues) {
      const relative = path.relative(process.cwd(), item.file) || item.file
      console.log(`${relative}:${item.line}  ${item.id}  ${item.tier}  ${item.message}`)
    }
    console.log('')
    console.log(`扫描 ${files.length} 个文件：FLOOR ${failCount}，WARN ${warnCount}`)
    if (warnCount > 0 && failCount === 0) {
      console.log('提示：WARN 需要人工确认；脚本没报错不等于设计通过。')
    }
  }

  process.exit(failCount > 0 ? 1 : 0)
}

main()
