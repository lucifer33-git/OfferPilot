/**
 * 社区 mock 数据源（DEV ONLY）
 * -------------------------------------------------
 * 对齐 `backend/docs/api/31-community.md`：camelCase 字段、`list/page/pageSize/total` 分页、
 * 发帖/评论返回 `moderation` 三态。列表按后端新逻辑：已发布内容 + 当前登录用户自己的
 * 待审核帖子；不会把别人的待审内容放进列表。
 * 便于演示审核分支：正文含 `#flag` → flag；含 `#block` → block；含手机号/邮箱/学号 → flag。
 */
import communityFixture from './fixtures/community.json'
import userCenterFixture from './fixtures/user-center.json'
import { currentUser } from '@/composables/useAuth'

const posts = JSON.parse(JSON.stringify(communityFixture.posts))
const profile = userCenterFixture.profile || {}
/** 待审核内容只对作者本人可见，随列表返回但单独存储 */
const pendingPosts = [
  {
    id: 'mock-pending-post-001',
    title: '简历里的课程项目可以写成实习经历吗',
    author: { name: profile.name, school: profile.school, avatarText: (profile.name || '演').slice(0, 1) },
    tags: ['简历'],
    createdAt: '2026-11-06 21:10',
    repliesCount: 0,
    likes: 0,
    summary: '课程里做过的数据分析项目，想写进简历的实习经历部分，但担心面试被追问。',
    body: '课程里做过的数据分析项目，想写进简历的实习经历部分，但担心面试被追问。大家一般怎么处理这段经历？',
    status: 'PENDING',
    review: null,
    replies: [],
  },
]
/** 作者本人被驳回 / 隐藏的内容：列表与详情仍可见，并带 review 结果 */
const removedPosts = [
  {
    id: 'mock-removed-post-001',
    title: '求推荐：付费内推进大厂真的靠谱吗',
    author: { name: profile.name, school: profile.school, avatarText: (profile.name || '演').slice(0, 1) },
    tags: ['求职'],
    createdAt: '2026-11-05 09:42',
    repliesCount: 1,
    likes: 0,
    summary: '整理了某付费内推渠道的报价和承诺，想问问大家是否值得尝试。',
    body: '整理了某付费内推渠道的报价和承诺，想问问大家是否值得尝试。对方说可以保面试，但要先交一笔服务费。',
    status: 'REMOVED',
    review: {
      action: 'HIDE',
      reason: '内容包含付费内推引流与联系方式，已下架；修改后可重新提交。',
      reviewed_at: '2026-11-05 10:20',
    },
    replies: [
      {
        id: 'mock-removed-reply-001',
        author: { name: profile.name, school: profile.school, avatarText: (profile.name || '演').slice(0, 1) },
        createdAt: '2026-11-05 10:02',
        content: '补充一下对方的联系方式，想了解的同学可以私聊我。',
        status: 'REMOVED',
        review: {
          action: 'REJECT',
          reason: '评论包含联系方式与引流，已驳回。',
          reviewed_at: '2026-11-05 10:21',
        },
      },
      {
        id: 'mock-pending-reply-001',
        author: { name: profile.name, school: profile.school, avatarText: (profile.name || '演').slice(0, 1) },
        createdAt: '2026-11-05 10:03',
        content: '我也想了解这个渠道，蹲一个后续。',
        status: 'PENDING',
        review: null,
      },
    ],
  },
  {
    id: 'mock-removed-post-002',
    title: '转载：某课程完整资料（含下载链接）',
    author: { name: profile.name, school: profile.school, avatarText: (profile.name || '演').slice(0, 1) },
    tags: ['资料'],
    createdAt: '2026-11-03 16:40',
    repliesCount: 0,
    likes: 0,
    summary: '整理了一部分课程资料，网盘链接放在正文里。',
    body: '整理了一部分课程资料，网盘链接放在正文里，需要的同学自取。',
    status: 'REMOVED',
    review: {
      action: 'REJECT',
      reason: '资料版权来源不明，且包含多个外链，驳回。',
      reviewed_at: '2026-11-03 18:02',
    },
    replies: [],
  },
]

/** 同一毫秒内连续发帖/评论时避免 id 冲突 */
let idSeed = 0
function nextId(prefix) {
  idSeed += 1
  return `${prefix}-${Date.now().toString(36)}-${idSeed}`
}

// 与后端 moderation.py 的规则分层保持一致：明确违规 block，广告/隐私/外链 flag
const BLOCK_PATTERN = /#block|刷单|返利|博彩|赌博|代考|代写论文|跑分|洗钱/
const FLAG_PATTERN = /#flag|加微信|加\s*V|加v|私聊我|扫码|进群|QQ群|联系方式|付费内推|内推收费|兼职日结|1[3-9]\d{9}|[\w.+-]+@[\w-]+\.[\w.]+|20\d{8}/

function formatCst(date = new Date()) {
  const shifted = new Date(date.getTime() + 8 * 60 * 60 * 1000)
  return shifted.toISOString().slice(0, 16).replace('T', ' ')
}

function currentAuthor() {
  const profile = userCenterFixture.profile || {}
  const name = currentUser.value?.nickname || profile.name || '演示用户'
  return {
    name,
    school: profile.school || '上海财经大学',
    avatarText: name.slice(0, 1),
  }
}

function summaryOf(body) {
  return String(body).replace(/\s+/g, ' ').trim().slice(0, 80)
}

/** 规则审核：block 优先于 flag，其余 allow */
function moderate(title, body) {
  const text = `${title}\n${body}`
  if (BLOCK_PATTERN.test(text)) {
    return {
      decision: 'block',
      reason_code: 'AD',
      reason: '内容包含广告引流或付费内推信息，未通过社区审核',
      source: 'rule',
      audit_content_id: `audit-${Date.now()}`,
    }
  }
  if (FLAG_PATTERN.test(text)) {
    return {
      decision: 'flag',
      reason_code: 'RULE_PII',
      reason: '内容包含可能的联系方式或个人信息，已转人工审核',
      source: 'rule',
      audit_content_id: `audit-${Date.now()}`,
    }
  }
  return {
    decision: 'allow',
    reason_code: 'OK',
    reason: '符合社区规范',
    source: 'rule',
    audit_content_id: `audit-${Date.now()}`,
  }
}

function paginate(list, url) {
  const page = Math.max(Number(url.searchParams.get('page')) || 1, 1)
  const pageSize = Math.max(Number(url.searchParams.get('pageSize')) || 5, 1)
  const start = (page - 1) * pageSize
  return {
    list: list.slice(start, start + pageSize),
    page,
    pageSize,
    total: list.length,
  }
}

function createPostRoute(body) {
  const title = String(body?.title || '').trim()
  const content = String(body?.body || '').trim()
  if (title.length < 2 || title.length > 120) {
    return { code: 10001, message: '标题需为 2–120 个字符', data: null, status: 422 }
  }
  if (content.length < 2 || content.length > 2000) {
    return { code: 10001, message: '正文需为 2–2000 个字符', data: null, status: 422 }
  }
  const tags = [...new Set(Array.isArray(body?.tags) ? body.tags.map((t) => String(t).trim()) : [])]
    .filter(Boolean)
    .slice(0, 5)

  const moderation = moderate(title, content)
  if (moderation.decision === 'block') {
    return {
      code: 80003,
      message: `内容审核未通过：${moderation.reason}`,
      data: null,
      status: 422,
    }
  }

  const isPending = moderation.decision === 'flag'
  const post = {
    id: nextId('post'),
    title,
    author: currentAuthor(),
    tags,
    createdAt: formatCst(),
    repliesCount: 0,
    likes: 0,
    summary: summaryOf(content),
    body: content,
    replies: [],
    status: isPending ? 'PENDING' : 'PUBLISHED',
  }
  if (isPending) pendingPosts.unshift(post)
  else posts.unshift(post)

  return { code: 0, message: 'created', data: { post, moderation } }
}

function createCommentRoute(postId, body) {
  const content = String(body?.body || '').trim()
  if (content.length < 2 || content.length > 1000) {
    return { code: 10001, message: '评论需为 2–1000 个字符', data: null, status: 422 }
  }
  const post = posts.find((item) => item.id === postId)
  if (!post) return { code: 80001, message: '帖子不存在或已删除', data: null, status: 404 }

  const moderation = moderate('', content)
  if (moderation.decision === 'block') {
    return {
      code: 80003,
      message: `内容审核未通过：${moderation.reason}`,
      data: null,
      status: 422,
    }
  }

  const comment = {
    id: nextId('reply'),
    postId,
    author: currentAuthor(),
    createdAt: formatCst(),
    content,
    status: moderation.decision === 'flag' ? 'PENDING' : 'PUBLISHED',
    likes: 0,
    likedByMe: false,
  }
  post.replies.push(comment)
  if (moderation.decision === 'allow') {
    post.repliesCount += 1
  }

  return { code: 0, message: 'created', data: { comment, moderation } }
}

/**
 * 点赞 / 取消点赞（mock 单用户视角）：与后端一致地幂等，
 * 仅 PUBLISHED 帖子可点赞，返回 { postId, liked, likes }。
 */
function toggleLikeRoute(postId, liked) {
  const post = [...posts, ...pendingPosts, ...removedPosts].find(
    (item) => item.id === postId,
  )
  if (!post) {
    return { code: 80001, message: '帖子不存在或已删除', data: null, status: 404 }
  }
  if ((post.status || 'PUBLISHED') !== 'PUBLISHED') {
    return { code: 80006, message: '帖子当前不可点赞', data: null, status: 403 }
  }

  const current = post.likedByMe === true
  if (liked && !current) {
    post.likedByMe = true
    post.likes = (post.likes || 0) + 1
  } else if (!liked && current) {
    post.likedByMe = false
    post.likes = Math.max(0, (post.likes || 0) - 1)
  } else {
    post.likedByMe = liked
  }

  return {
    code: 0,
    message: 'ok',
    data: { postId, liked: post.likedByMe === true, likes: post.likes || 0 },
  }
}

/** 在所有帖子（含待审 / 已处置）的回复里定位评论 */
function findComment(commentId) {
  const allPosts = [...posts, ...pendingPosts, ...removedPosts]
  for (const post of allPosts) {
    const comment = (post.replies || []).find((item) => item.id === commentId)
    if (comment) return { post, comment }
  }
  return null
}

/**
 * 评论点赞 / 取消点赞（mock 单用户视角）：与后端一致地幂等，
 * 评论与其所属帖子都必须是 PUBLISHED。
 */
function toggleCommentLikeRoute(commentId, liked) {
  const found = findComment(commentId)
  if (!found) {
    return { code: 80002, message: '评论不存在或已删除', data: null, status: 404 }
  }
  const { post, comment } = found
  const postPublished = (post.status || 'PUBLISHED') === 'PUBLISHED'
  const commentPublished = (comment.status || 'PUBLISHED') === 'PUBLISHED'
  if (!postPublished || !commentPublished) {
    return { code: 80006, message: '评论当前不可点赞', data: null, status: 403 }
  }

  const current = comment.likedByMe === true
  if (liked && !current) {
    comment.likedByMe = true
    comment.likes = (comment.likes || 0) + 1
  } else if (!liked && current) {
    comment.likedByMe = false
    comment.likes = Math.max(0, (comment.likes || 0) - 1)
  } else {
    comment.likedByMe = liked
  }

  return {
    code: 0,
    message: 'ok',
    data: {
      commentId,
      liked: comment.likedByMe === true,
      likes: comment.likes || 0,
    },
  }
}

/**
 * 处理 `/api/v1/community/**`；未命中返回 null 交给其它 mock 路由。
 */
export function handleCommunityStoreRoute(path, method, body, url, empty = false) {
  if (path === '/api/v1/community/posts' && method === 'GET') {
    // 只有登录用户能看到自己的待审帖；未登录时列表只有已发布内容
    const visible = currentUser.value ? [...pendingPosts, ...removedPosts, ...posts] : posts
    const list = empty
      ? []
      : visible.map(({ body: _body, replies: _replies, ...summary }) => summary)
    return {
      code: 0,
      message: 'ok',
      data: empty ? { list: [], page: 1, pageSize: 5, total: 0 } : paginate(list, url),
    }
  }

  if (path === '/api/v1/community/posts' && method === 'POST') {
    return createPostRoute(body)
  }

  const commentLikeMatch = /^\/api\/v1\/community\/comments\/([^/]+)\/like$/.exec(path)
  if (commentLikeMatch) {
    if (method === 'PUT') return toggleCommentLikeRoute(commentLikeMatch[1], true)
    if (method === 'DELETE') return toggleCommentLikeRoute(commentLikeMatch[1], false)
    return null
  }

  const match = /^\/api\/v1\/community\/posts\/([^/]+)(\/comments|\/like)?$/.exec(path)
  if (!match) return null

  const id = match[1]
  if (method === 'POST' && match[2] === '/comments') {
    return createCommentRoute(id, body)
  }

  if (match[2] === '/like') {
    if (method === 'PUT') return toggleLikeRoute(id, true)
    if (method === 'DELETE') return toggleLikeRoute(id, false)
    return null
  }

  if (method === 'GET') {
    const post = empty
      ? null
      : [...posts, ...pendingPosts, ...removedPosts].find((item) => item.id === id)
    if (!post) {
      return { code: 80001, message: '帖子不存在或已删除', data: null, status: 404 }
    }
    return { code: 0, message: 'ok', data: post }
  }
  return null
}
