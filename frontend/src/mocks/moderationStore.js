/**
 * 管理端内容审核 mock（仅 DEV）
 * -------------------------------------------------
 * 覆盖 `GET /admin/moderation/posts|comments` 与 `PATCH .../{id}`：
 * - status 只接受 PENDING / PUBLISHED / REMOVED，驳回与隐藏都落到 REMOVED；
 * - school-admin 场景只看本校 SUFE，admin 场景看全部；
 * - 非法状态流转返回 `409 / 80008`，理由缺失返回 `422 / 10001`。
 */
import { getScenario } from './scenario'

const now = () => new Date().toLocaleString('zh-CN', { hour12: false })

const moderation = (reasonCode, reasonText, source = 'rule') => ({
  decision: 'flag',
  reason_code: reasonCode,
  reason_text: reasonText,
  source,
  model: source === 'llm' ? 'deepseek-chat' : null,
  error_kind: null,
  created_at: '2026-11-06 17:30',
})

const queue = [
  {
    content_type: 'POST',
    id: 'mod-post-001',
    title: '秋招面经求助：简历里的项目怎么讲',
    excerpt: '最近在准备秋招，项目经历写了两段，但面试官总说讲得没有重点……',
    status: 'PENDING',
    author: {
      student_id: '20******56',
      nickname: '陈思远',
      school_code: 'SUFE',
      school_name: '上海财经大学',
    },
    moderation: moderation('RULE_LINK', '外链数量超过 2 个，已转人工复核'),
    created_at: '2026-11-06 17:30',
    review: null,
  },
  {
    content_type: 'POST',
    id: 'mod-post-002',
    title: '内推信息分享（含联系方式）',
    excerpt: '帮朋友转一条内推，感兴趣的同学可以加我……',
    status: 'PENDING',
    author: {
      student_id: '20******88',
      nickname: '李思睿',
      school_code: 'BUPT',
      school_name: '北京邮电大学',
    },
    moderation: moderation('AD', '疑似广告或引流（加微信、扫码、付费内推等）'),
    created_at: '2026-11-07 09:12',
    review: null,
  },
  {
    content_type: 'POST',
    id: 'mod-post-003',
    title: 'SQL 复盘笔记：窗口函数常见坑',
    excerpt: '整理了自己踩过的窗口函数坑位，包括 partition by 和 order by 的组合。',
    status: 'PUBLISHED',
    author: {
      student_id: '10******56',
      nickname: '周予安',
      school_code: 'WHUT',
      school_name: '武汉理工大学',
    },
    moderation: { ...moderation('OK', '符合社区规范'), decision: 'allow' },
    created_at: '2026-11-05 20:40',
    review: null,
  },
  {
    content_type: 'POST',
    id: 'mod-post-004',
    title: '关于实习薪资的讨论',
    excerpt: '想和大家聊聊日常实习的薪资范围，以及怎么和 HR 谈……',
    status: 'REMOVED',
    author: {
      student_id: '20******56',
      nickname: '陈思远',
      school_code: 'SUFE',
      school_name: '上海财经大学',
    },
    moderation: moderation('AD', '正文末尾附带付费咨询入口'),
    created_at: '2026-11-04 14:20',
    review: {
      action: 'HIDE',
      reason: '正文包含付费咨询引流，已下架；修改后可重新提交。',
      reviewed_at: '2026-11-04 16:05',
    },
  },
  {
    content_type: 'POST',
    id: 'mod-post-005',
    title: '课程资料合集（网盘链接）',
    excerpt: '整理了一部分课程资料，网盘链接放在正文里……',
    status: 'REMOVED',
    author: {
      student_id: '20******88',
      nickname: '李思睿',
      school_code: 'BUPT',
      school_name: '北京邮电大学',
    },
    moderation: moderation('RULE_LINK', '外链数量超过 2 个'),
    created_at: '2026-11-03 11:02',
    review: {
      action: 'REJECT',
      reason: '资料版权来源不明，且包含多个外链，驳回。',
      reviewed_at: '2026-11-03 13:18',
    },
  },
  {
    content_type: 'COMMENT',
    id: 'mod-comment-001',
    post_id: 'mock-post-001',
    post_title: '秋招复盘：从简历到终面',
    excerpt: '我的微信号是 138****8000，有需要可以私聊……',
    status: 'PENDING',
    author: {
      student_id: '20******56',
      nickname: '陈思远',
      school_code: 'SUFE',
      school_name: '上海财经大学',
    },
    moderation: moderation('RULE_PII', '包含手机号、邮箱、身份证或疑似学号'),
    created_at: '2026-11-07 10:15',
    review: null,
  },
  {
    content_type: 'COMMENT',
    id: 'mod-comment-002',
    post_title: '面试被问到的三个问题',
    post_id: 'mock-post-002',
    excerpt: '这种面经也能叫干货？楼主怕不是来凑数的吧……',
    status: 'PENDING',
    author: {
      student_id: '20******88',
      nickname: '李思睿',
      school_code: 'BUPT',
      school_name: '北京邮电大学',
    },
    moderation: moderation('ABUSE', '存在辱骂或人身攻击倾向'),
    created_at: '2026-11-07 11:42',
    review: null,
  },
  {
    content_type: 'COMMENT',
    id: 'mod-comment-003',
    post_title: 'SQL 复盘笔记：窗口函数常见坑',
    post_id: 'mod-post-003',
    excerpt: 'partition by 那段很有帮助，感谢分享。',
    status: 'PUBLISHED',
    author: {
      student_id: '10******56',
      nickname: '周予安',
      school_code: 'WHUT',
      school_name: '武汉理工大学',
    },
    moderation: { ...moderation('OK', '符合社区规范'), decision: 'allow' },
    created_at: '2026-11-06 09:03',
    review: null,
  },
  {
    content_type: 'COMMENT',
    id: 'mod-comment-004',
    post_title: '关于实习薪资的讨论',
    post_id: 'mod-post-004',
    excerpt: '想了解更多可以看我主页的付费咨询说明。',
    status: 'REMOVED',
    author: {
      student_id: '20******56',
      nickname: '陈思远',
      school_code: 'SUFE',
      school_name: '上海财经大学',
    },
    moderation: moderation('AD', '疑似广告或引流'),
    created_at: '2026-11-04 15:12',
    review: {
      action: 'HIDE',
      reason: '评论用于导流付费咨询，随帖子一并下架。',
      reviewed_at: '2026-11-04 16:06',
    },
  },
  {
    content_type: 'COMMENT',
    id: 'mod-comment-005',
    post_title: '课程资料合集（网盘链接）',
    post_id: 'mod-post-005',
    excerpt: '链接失效了，楼主能补一下吗？',
    status: 'REMOVED',
    author: {
      student_id: '20******88',
      nickname: '李思睿',
      school_code: 'BUPT',
      school_name: '北京邮电大学',
    },
    moderation: moderation('RULE_LINK', '外链数量超过 2 个'),
    created_at: '2026-11-03 12:40',
    review: {
      action: 'REJECT',
      reason: '主帖因版权与多外链被驳回，关联评论一并驳回。',
      reviewed_at: '2026-11-03 13:20',
    },
  },
]

function pagePayload(list, url) {
  const page = Math.max(1, Number(url.searchParams.get('page') || 1))
  const pageSize = Math.min(50, Math.max(1, Number(url.searchParams.get('page_size') || 10)))
  const start = (page - 1) * pageSize
  return {
    items: list.slice(start, start + pageSize),
    page,
    page_size: pageSize,
    total: list.length,
    has_next: start + pageSize < list.length,
  }
}

function isSchoolAdminScenario() {
  return getScenario() === 'school-admin'
}

function handleQueue(contentType, url, empty) {
  if (empty) return { code: 0, message: 'ok', data: pagePayload([], url) }
  const status = url.searchParams.get('status') || 'PENDING'
  if (!['PENDING', 'PUBLISHED', 'REMOVED'].includes(status)) {
    return { code: 10001, message: '状态参数非法', data: null, status: 422 }
  }
  const schoolCode = url.searchParams.get('school_code')
  let list = queue.filter((item) => item.content_type === contentType && item.status === status)
  if (isSchoolAdminScenario()) {
    list = list.filter((item) => item.author.school_code === 'SUFE')
  } else if (schoolCode) {
    list = list.filter((item) => item.author.school_code === schoolCode)
  }
  return { code: 0, message: 'ok', data: pagePayload(list, url) }
}

function handleReview(contentType, id, body = {}) {
  const item = queue.find((row) => row.content_type === contentType && row.id === id)
  if (!item) {
    return contentType === 'POST'
      ? { code: 80001, message: '帖子不存在', data: null, status: 404 }
      : { code: 80002, message: '评论不存在', data: null, status: 404 }
  }
  const action = String(body.action || '')
  const reason = String(body.reason || '').trim()
  if (!['APPROVE', 'REJECT', 'HIDE'].includes(action)) {
    return { code: 10001, message: '处置动作非法', data: null, status: 422 }
  }
  if ((action === 'REJECT' || action === 'HIDE') && !reason) {
    return { code: 10001, message: '驳回与隐藏必须填写理由', data: null, status: 422 }
  }
  const allowedFrom = {
    APPROVE: ['PENDING', 'PUBLISHED'],
    REJECT: ['PENDING', 'REMOVED'],
    HIDE: ['PUBLISHED', 'REMOVED'],
  }
  if (!allowedFrom[action].includes(item.status)) {
    return { code: 80008, message: '内容当前状态不允许该处置', data: null, status: 409 }
  }
  if (action === 'APPROVE' && item.status === 'PENDING') {
    item.status = 'PUBLISHED'
    item.review = { action, reason: '', reviewed_at: now() }
  } else if (action !== 'APPROVE' && item.status !== 'REMOVED') {
    item.status = 'REMOVED'
    item.review = { action, reason, reviewed_at: now() }
  }
  return {
    code: 0,
    message: 'ok',
    data: { content_type: contentType, id, status: item.status, review: item.review },
  }
}

export function handleModerationStoreRoute(path, method, body, url = new URL('http://localhost'), empty = false) {
  const postQueue = path.match(/^\/api\/v1\/admin\/moderation\/posts$/)
  if (postQueue && method === 'GET') return handleQueue('POST', url, empty)
  const commentQueue = path.match(/^\/api\/v1\/admin\/moderation\/comments$/)
  if (commentQueue && method === 'GET') return handleQueue('COMMENT', url, empty)

  const postReview = path.match(/^\/api\/v1\/admin\/moderation\/posts\/([^/]+)$/)
  if (postReview && method === 'PATCH') {
    return handleReview('POST', decodeURIComponent(postReview[1]), body)
  }
  const commentReview = path.match(/^\/api\/v1\/admin\/moderation\/comments\/([^/]+)$/)
  if (commentReview && method === 'PATCH') {
    return handleReview('COMMENT', decodeURIComponent(commentReview[1]), body)
  }
  return null
}
