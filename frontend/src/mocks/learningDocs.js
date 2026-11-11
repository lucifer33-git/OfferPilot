/**
 * 学习文档种子（DEV ONLY）
 * -------------------------------------------------
 * 直接读取 backend/data/learning 下的 index.json 与 markdown，
 * 作为 mock 资源库与批量导入的真实数据来源，避免前后端各维护一份文案。
 * 本模块只在 DEV mock 链路被引用，生产构建不会打包这些文档。
 */
import learningIndex from '../../../backend/data/learning/index.json'

const markdownModules = import.meta.glob('../../../backend/data/learning/*.md', {
  eager: true,
  query: '?raw',
  import: 'default',
})

function readMarkdown(filename) {
  const suffix = `/backend/data/learning/${filename}`
  const key = Object.keys(markdownModules).find((path) => path.endsWith(suffix))
  return key ? String(markdownModules[key] || '') : ''
}

/** 去掉 markdown 顶部的 front matter，正文从第一个空行后开始 */
export function stripFrontMatter(text) {
  const source = String(text || '').replace(/\r\n?/g, '\n')
  if (!source.startsWith('---\n')) return source.trim()
  const end = source.indexOf('\n---', 4)
  if (end === -1) return source.trim()
  return source.slice(end + 4).trim()
}

/** 极简 front matter 解析：仅支持 key: value 与 `- item` 列表 */
export function parseFrontMatter(text) {
  const source = String(text || '').replace(/\r\n?/g, '\n')
  if (!source.startsWith('---\n')) return {}
  const end = source.indexOf('\n---', 4)
  if (end === -1) return {}

  const meta = {}
  let listKey = ''
  source
    .slice(4, end)
    .split('\n')
    .forEach((line) => {
      const trimmed = line.trim()
      if (!trimmed) return
      if (trimmed.startsWith('- ') && listKey) {
        meta[listKey].push(trimmed.slice(2).trim())
        return
      }
      const pair = /^([A-Za-z0-9_]+)\s*:\s*(.*)$/.exec(trimmed)
      if (!pair) return
      const [, key, rawValue] = pair
      const value = rawValue.replace(/^['"]|['"]$/g, '').trim()
      if (!value) {
        meta[key] = []
        listKey = key
        return
      }
      listKey = ''
      if (key === 'tags' || key === 'prerequisites') {
        meta[key] = value
          .replace(/^\[|\]$/g, '')
          .split(/[,，、]/)
          .map((item) => item.trim())
          .filter(Boolean)
      } else if (key === 'minutes' || key === 'sort_weight') {
        meta[key] = Number(value)
      } else {
        meta[key] = value
      }
    })
  return meta
}

/** 后端 index.json 可能用枚举分类，页面统一成中文类目 */
const CATEGORY_LABELS = {
  COMPUTER: '计算机类',
  COMPUTER_SCIENCE: '计算机类',
  FINANCE_ACCOUNTING: '金融/财会类',
  FINANCE: '金融/财会类',
  ACCOUNTING: '金融/财会类',
  ENGLISH_GRAMMAR: '英语语法',
  MATH_CALCULUS: '高等数学',
  MATH_LINEAR_ALGEBRA: '线性代数',
  MATH_PROB_STATS: '概率论与数理统计',
}

/** 支持的分类：两个求职方向 + 四个公共课方向 */
const SEED_CATEGORIES = [
  '计算机类',
  '金融/财会类',
  '英语语法',
  '高等数学',
  '线性代数',
  '概率论与数理统计',
]

export function resolveCategory(value) {
  const raw = String(value || '').trim()
  return CATEGORY_LABELS[raw.toUpperCase()] || raw
}

/** 把 index.json + markdown 组装成资源记录（字段名按临时后端约定） */
export function buildSeedResources() {
  return learningIndex.resources
    .map((meta) => {
      const body = stripFrontMatter(readMarkdown(meta.file))
      if (!body) return null
      const category = resolveCategory(meta.category)
      if (!SEED_CATEGORIES.includes(category)) return null
      return {
        id: meta.id,
        title: meta.title,
        category,
        category_key: meta.category,
        summary: meta.summary || '',
        tags: meta.tags || [],
        audience: Array.isArray(meta.audience) ? meta.audience.join('、') : meta.audience || '',
        level: meta.difficulty || meta.level || 'BEGINNER',
        estimated_minutes: meta.estimated_minutes || 0,
        prerequisites: meta.prerequisites || [],
        body_markdown: body,
        source_type: 'SELF',
        source_url: '',
        source_domain: '',
        status: meta.status || 'PUBLISHED',
        sort_weight: meta.sort_weight || 0,
      }
    })
    .filter(Boolean)
}

export { learningIndex }
