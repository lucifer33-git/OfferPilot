/**
 * 智能体命令 mock（DEV ONLY）
 * -------------------------------------------------
 * 对齐 `backend/docs/api/30-agent.md`：POST /agent/commands 返回
 * `{ command, intent, answer, entries, skills, suggestions, requires_auth, authenticated, model_used }`。
 * 命令解析与知识检索都由「后端」完成（mock 模拟），前端不硬编码答案。
 * `/help`、`/metric`、`/resources` 不依赖模型密钥；`/gaps` 需要登录。
 */
import { currentUser, getToken } from '@/composables/useAuth'
import { mockSkills } from './profileStore'

const SKILLS = [
  { usage: '/help [关键词]', description: '查看可用命令；带关键词时检索知识库', requires_auth: false },
  { usage: '/gaps', description: '查看画像与目标岗位的技能缺口', requires_auth: true },
  { usage: '/metric <指标>', description: '查询数据口径，如 薪资、样本量、匹配度', requires_auth: false },
  { usage: '/resources <技能>', description: '查询学习资源，如 Python、SQL、面试', requires_auth: false },
]

const METRIC_ENTRIES = [
  {
    slug: 'data-salary',
    title: '薪资字段口径',
    content: '薪资只使用库内真实存在的 salary_min / salary_max；未公开时展示「来源未公开」，不做估算或补零。',
    keywords: ['薪资', '工资', 'salary', '未公开'],
  },
  {
    slug: 'data-sample',
    title: '岗位样本量口径',
    content: '样本量以看板接口返回的 total 为准，仅代表本次采集样本，不等于全市场岗位总量。',
    keywords: ['样本', '总量', '岗位', 'total'],
  },
  {
    slug: 'data-match',
    title: '匹配度口径',
    content: '匹配度是画像与目标岗位结构化字段的规则化契合度，用于排序与改进方向，不是录取概率。',
    keywords: ['匹配', 'match', '分数'],
  },
  {
    slug: 'data-coverage',
    title: '数据覆盖率口径',
    content: '覆盖率表示命中岗位中有结构化技能关系的占比；覆盖率过低时市场结论只作参考。',
    keywords: ['覆盖率', 'coverage', '置信度'],
  },
]

const RESOURCE_ENTRIES = [
  {
    slug: 'learn-python',
    title: 'Python 学习资源',
    content: '官方中文教程打基础 → LeetCode/牛客简单题练语法 → 用真实小项目完成从语法到工程化。',
    keywords: ['python', '编程', '教程'],
  },
  {
    slug: 'learn-sql',
    title: 'SQL 学习资源',
    content: 'SQLBolt 交互式入门 → LeetCode 数据库题库练 JOIN/聚合 → 再练窗口函数与执行计划。',
    keywords: ['sql', '数据库', '窗口函数'],
  },
  {
    slug: 'learn-interview',
    title: '面试准备资源',
    content: '整理 3–5 个项目 STAR 复盘 → 限时算法练习 → 模拟面试录音复述项目与岗位匹配点。',
    keywords: ['面试', '刷题', 'leetcode', 'star'],
  },
]

function searchEntries(entries, keyword) {
  const text = keyword.trim().toLowerCase()
  if (!text) return []
  return entries.filter((entry) =>
    [entry.title, entry.content, ...entry.keywords].join(' ').toLowerCase().includes(text),
  )
}

function gapsAnswer() {
  const names = mockSkills().map((item) => item.name)
  const name = currentUser.value?.nickname || '同学'
  return (
    `${name}，当前画像技能：${names.join('、') || '暂无技能记录'}。\n` +
    '目标岗位技能缺口（mock 示例）：SQL 窗口函数、数据可视化、项目复盘表达。\n' +
    '建议先补 SQL 窗口函数，再用一个真实数据集做完整分析项目。'
  )
}

function ok(command, intent, data) {
  return {
    code: 0,
    message: 'ok',
    data: {
      command,
      intent,
      authenticated: Boolean(getToken()),
      requires_auth: intent === 'gaps',
      model_used: false,
      ...data,
    },
  }
}

/** 处理 POST /api/v1/agent/commands */
export function handleAgentCommandRoute(body) {
  const raw = String(body?.command || '').trim()
  if (!raw.startsWith('/')) {
    return { code: 10010, message: '命令必须以 / 开头，发送 /help 查看可用命令', data: null, status: 200 }
  }

  const [name, ...rest] = raw.slice(1).split(/\s+/)
  const keyword = rest.join(' ')
  const command = `/${name}`

  if (name.toLowerCase() === 'help') {
    const entries = searchEntries([...METRIC_ENTRIES, ...RESOURCE_ENTRIES], keyword)
    return ok(command, 'help', {
      answer: keyword
        ? `与「${keyword}」相关的知识条目共 ${entries.length} 条。`
        : 'OfferPilot 命令入口支持以下命令；命令由知识库直接回答，不需要配置模型密钥。',
      entries,
      skills: SKILLS,
      suggestions: ['/help 薪资', '/metric 薪资', '/resources Python', '/gaps'],
    })
  }

  if (name.toLowerCase() === 'gaps') {
    if (!getToken()) {
      return { code: 20001, message: '请先登录后再查看技能缺口', data: null, status: 200 }
    }
    return ok(command, 'gaps', {
      answer: gapsAnswer(),
      entries: [],
      skills: [],
      suggestions: ['/resources SQL', '/help 匹配度'],
    })
  }

  if (name.toLowerCase() === 'metric') {
    const entries = searchEntries(METRIC_ENTRIES, keyword)
    return ok(command, 'metric', {
      answer: entries.length
        ? `共找到 ${entries.length} 条数据口径。`
        : '可用指标：薪资、样本量、匹配度、覆盖率；例如发送 /metric 薪资。',
      entries,
      skills: [],
      suggestions: ['/metric 薪资', '/metric 匹配度'],
    })
  }

  if (name.toLowerCase() === 'resources') {
    const entries = searchEntries(RESOURCE_ENTRIES, keyword)
    return ok(command, 'resources', {
      answer: entries.length
        ? `共找到 ${entries.length} 条学习资源。`
        : '可用技能：Python、SQL、面试准备；例如发送 /resources Python。',
      entries,
      skills: [],
      suggestions: ['/resources Python', '/resources SQL', '/resources 面试'],
    })
  }

  return {
    code: 10010,
    message: `不支持的命令：${command}，发送 /help 查看可用命令`,
    data: null,
    status: 200,
  }
}
