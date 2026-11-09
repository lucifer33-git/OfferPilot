import { beforeEach, describe, expect, it, vi } from 'vitest'

const { requestMock } = vi.hoisted(() => ({ requestMock: vi.fn() }))

vi.mock('@/api/client', () => ({ request: requestMock }))

import { likeComment, unlikeComment } from '@/api/community'
import { handleCommunityStoreRoute } from '@/mocks/communityStore'

describe('评论点赞接口适配层', () => {
  beforeEach(() => {
    requestMock.mockReset()
  })

  it('likeComment 走 PUT 并归一化返回', async () => {
    requestMock.mockResolvedValue({ commentId: 'c1', liked: true, likes: 4 })

    const result = await likeComment('c1')

    expect(requestMock).toHaveBeenCalledWith('/community/comments/c1/like', {
      method: 'PUT',
    })
    expect(result).toEqual({ commentId: 'c1', liked: true, likes: 4 })
  })

  it('unlikeComment 走 DELETE 并归一化返回', async () => {
    requestMock.mockResolvedValue({ commentId: 'c1', liked: false, likes: 3 })

    const result = await unlikeComment('c1')

    expect(requestMock).toHaveBeenCalledWith('/community/comments/c1/like', {
      method: 'DELETE',
    })
    expect(result).toEqual({ commentId: 'c1', liked: false, likes: 3 })
  })

  it('字段缺失时回落到安全默认值', async () => {
    requestMock.mockResolvedValue({})

    await expect(likeComment('c2')).resolves.toEqual({
      commentId: '',
      liked: false,
      likes: 0,
    })
  })
})

describe('社区 mock 数据源的评论点赞行为', () => {
  const url = new URL('http://mock.local/api/v1/community/posts')
  const likePath = (id) => `/api/v1/community/comments/${id}/like`

  /** 取第一篇已发布帖子及其第一条评论 */
  function firstComment() {
    const list = handleCommunityStoreRoute(
      '/api/v1/community/posts',
      'GET',
      null,
      url,
    )
    const postId = list.data.list[0].id
    const detail = handleCommunityStoreRoute(
      `/api/v1/community/posts/${postId}`,
      'GET',
      null,
      url,
    )
    const reply = detail.data.replies[0]
    return { postId, reply }
  }

  it('点赞 / 取消点赞幂等，计数不会重复或为负', () => {
    const { reply } = firstComment()
    const baseLikes = reply.likes ?? 0

    const initial = handleCommunityStoreRoute(likePath(reply.id), 'DELETE', null, url)
    expect(initial.data).toEqual({
      commentId: reply.id,
      liked: false,
      likes: baseLikes,
    })

    const liked = handleCommunityStoreRoute(likePath(reply.id), 'PUT', null, url)
    expect(liked.data).toEqual({
      commentId: reply.id,
      liked: true,
      likes: baseLikes + 1,
    })

    const likedAgain = handleCommunityStoreRoute(likePath(reply.id), 'PUT', null, url)
    expect(likedAgain.data.likes).toBe(baseLikes + 1)

    const unliked = handleCommunityStoreRoute(likePath(reply.id), 'DELETE', null, url)
    expect(unliked.data).toEqual({
      commentId: reply.id,
      liked: false,
      likes: baseLikes,
    })

    const unlikedAgain = handleCommunityStoreRoute(
      likePath(reply.id),
      'DELETE',
      null,
      url,
    )
    expect(unlikedAgain.data.likes).toBe(baseLikes)
  })

  it('帖子详情会带出评论的 likedByMe 与计数', () => {
    const { postId, reply } = firstComment()
    const baseLikes = reply.likes ?? 0
    handleCommunityStoreRoute(likePath(reply.id), 'PUT', null, url)

    const detail = handleCommunityStoreRoute(
      `/api/v1/community/posts/${postId}`,
      'GET',
      null,
      url,
    )
    const liked = detail.data.replies.find((item) => item.id === reply.id)
    expect(liked.likedByMe).toBe(true)
    expect(liked.likes).toBe(baseLikes + 1)

    // 清理，避免影响其它用例
    handleCommunityStoreRoute(likePath(reply.id), 'DELETE', null, url)
  })

  it('待审评论不可点赞，未知评论返回 80002', () => {
    const pending = handleCommunityStoreRoute(
      likePath('mock-pending-reply-001'),
      'PUT',
      null,
      url,
    )
    expect(pending.code).toBe(80006)

    const missing = handleCommunityStoreRoute(likePath('missing-comment'), 'PUT', null, url)
    expect(missing.code).toBe(80002)
  })
})
