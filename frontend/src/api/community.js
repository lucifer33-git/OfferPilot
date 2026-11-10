/**
 * 交流社区接口适配层（`/api/v1/community/**`）
 * -------------------------------------------------
 * 契约见 `backend/docs/api/31-community.md`，该模块是通用约定的已知例外：
 * - 字段为 camelCase（`createdAt`、`repliesCount`、`pageSize`）；
 * - 分页为 `list / page / pageSize / total`，不是 `items / page_size / has_next`；
 * - 发帖 / 评论响应额外带 `moderation`（allow / flag / block 三态）。
 * 因此与其它接口的 `items` 信封在本文件单独适配，页面只消费统一后的模型。
 */
import { request } from './client'

/** 列表：已发布帖子 + 当前登录用户自己的待审帖（PENDING）；他人待审内容由后端隔离 */
export async function listPosts({ page = 1, pageSize = 5 } = {}) {
  const data = await request('/community/posts', { params: { page, pageSize } })
  return {
    list: Array.isArray(data?.list) ? data.list.map(normalizePost) : [],
    page: data?.page ?? page,
    pageSize: data?.pageSize ?? pageSize,
    total: data?.total ?? 0,
  }
}

/** 详情：`data` 直接是帖子对象（不是分页包装） */
export async function getPostDetail(id) {
  return normalizePost(await request(`/community/posts/${id}`), true)
}

/** 发帖：返回 { post, moderation }；flag 时 post.status=PENDING */
export async function createPost({ title, body, tags }) {
  const data = await request('/community/posts', {
    method: 'POST',
    body: { title, body, tags },
  })
  return {
    post: normalizePost(data?.post, true),
    moderation: normalizeModeration(data?.moderation),
  }
}

/** 评论：返回 { comment, moderation }；flag 时 comment 不会出现在详情回复里 */
export async function createComment(postId, body) {
  const data = await request(`/community/posts/${postId}/comments`, {
    method: 'POST',
    body: { body },
  })
  return {
    comment: normalizeComment(data?.comment),
    moderation: normalizeModeration(data?.moderation),
  }
}

/**
 * 点赞 / 取消点赞（幂等）
 * -------------------------------------------------
 * 后端 `PUT|DELETE /community/posts/{id}/like` 返回权威状态 `{ postId, liked, likes }`，
 * 页面先乐观更新，再用返回值校准，避免并发点赞时本地计数与服务器不一致。
 */
export async function likePost(postId) {
  return normalizeLike(
    await request(`/community/posts/${postId}/like`, { method: 'PUT' }),
  )
}

export async function unlikePost(postId) {
  return normalizeLike(
    await request(`/community/posts/${postId}/like`, { method: 'DELETE' }),
  )
}

/**
 * 评论点赞 / 取消点赞（幂等）
 * -------------------------------------------------
 * `PUT|DELETE /community/comments/{id}/like` 返回 `{ commentId, liked, likes }`。
 */
export async function likeComment(commentId) {
  return normalizeCommentLike(
    await request(`/community/comments/${commentId}/like`, { method: 'PUT' }),
  )
}

export async function unlikeComment(commentId) {
  return normalizeCommentLike(
    await request(`/community/comments/${commentId}/like`, { method: 'DELETE' }),
  )
}

function normalizeLike(data) {
  return {
    postId: data?.postId || '',
    liked: data?.liked === true,
    likes: Number.isFinite(data?.likes) ? data.likes : 0,
  }
}

function normalizeCommentLike(data) {
  return {
    commentId: data?.commentId || '',
    liked: data?.liked === true,
    likes: Number.isFinite(data?.likes) ? data.likes : 0,
  }
}

function normalizeAuthor(author) {
  return {
    name: author?.name || '匿名用户',
    school: author?.school || '',
    avatarText: author?.avatarText || (author?.name || '匿').slice(0, 1),
  }
}

function normalizePost(post, withBody = false) {
  if (!post) return null
  const model = {
    id: post.id,
    title: post.title || '',
    author: normalizeAuthor(post.author),
    tags: Array.isArray(post.tags) ? post.tags : [],
    createdAt: post.createdAt || '',
    repliesCount: post.repliesCount ?? 0,
    likes: post.likes ?? 0,
    likedByMe: post.likedByMe === true,
    summary: post.summary || '',
    status: post.status || 'PUBLISHED',
    review: normalizeReview(post.review),
  }
  if (withBody) {
    model.body = post.body || ''
    model.replies = Array.isArray(post.replies) ? post.replies.map(normalizeComment) : []
  }
  return model
}

function normalizeComment(comment) {
  if (!comment) return null
  return {
    id: comment.id,
    postId: comment.postId || '',
    author: normalizeAuthor(comment.author),
    createdAt: comment.createdAt || '',
    content: comment.content || '',
    status: comment.status || 'PUBLISHED',
    likes: comment.likes ?? 0,
    likedByMe: comment.likedByMe === true,
    review: normalizeReview(comment.review),
  }
}

/** 作者可见的人工处置结果：`{action, reason, reviewed_at}`；未处置时为 null */
function normalizeReview(review) {
  if (!review) return null
  return {
    action: review.action || '',
    reason: review.reason || '',
    reviewedAt: review.reviewed_at || '',
  }
}

function normalizeModeration(moderation) {
  if (!moderation) return null
  return {
    decision: moderation.decision || 'allow',
    reasonCode: moderation.reason_code || 'OK',
    reason: moderation.reason || '',
    source: moderation.source || 'rule',
    auditContentId: moderation.audit_content_id || '',
  }
}

/**
 * 作者端审核状态 → 统一文案
 * - PENDING：审核中；有理由时带理由，否则说明已转人工复核；
 * - REMOVED：按 review.action 区分「已驳回 / 已隐藏」，并带理由与处置时间。
 */
export function describeReviewState(item) {
  const status = item?.status || 'PUBLISHED'
  if (status === 'PENDING') {
    return {
      label: '审核中',
      tone: 'pending',
      detail: item.review?.reason || '内容已转人工复核，通过后其他同学可见',
    }
  }
  if (status === 'REMOVED') {
    const label = item.review?.action === 'HIDE' ? '已隐藏' : '已驳回'
    const parts = []
    if (item.review?.reason) parts.push(`理由：${item.review.reason}`)
    if (item.review?.reviewedAt) parts.push(item.review.reviewedAt)
    return { label, tone: 'removed', detail: parts.join(' · ') || '该内容已处置' }
  }
  return { label: '', tone: '', detail: '' }
}

/** 审核/社区错误码 → 用户可理解文案；block 直接展示后端给出的可读原因 */
export function describeCommunityError(error, action = '评论') {
  if (error?.code === 80003) {
    return error.message || '内容未通过审核，请修改后重新提交'
  }
  if (error?.code === 80001) return '帖子不存在或已被删除'
  // 80006 的实体（帖子/评论）由后端区分，优先使用后端文案，避免把评论写成「帖子」
  if (error?.code === 80006) return error.message || `当前内容不可${action}`
  if (error?.code === 10001) return error.message || '标题或正文不符合长度要求'
  if (error?.code === 20001) return '请先登录后再操作'
  return error?.message || '操作失败，请稍后重试'
}
