import { beforeEach, describe, expect, it, vi } from 'vitest'

const { requestMock } = vi.hoisted(() => ({ requestMock: vi.fn() }))

vi.mock('@/api/client', () => ({ request: requestMock }))

import { describeCommunityError, likePost, unlikePost } from '@/api/community'
import { handleCommunityStoreRoute } from '@/mocks/communityStore'

describe('社区点赞接口适配层', () => {
  beforeEach(() => {
    requestMock.mockReset()
  })

  it('likePost 走 PUT 并归一化返回', async () => {
    requestMock.mockResolvedValue({ postId: 'p1', liked: true, likes: 3 })

    const result = await likePost('p1')

    expect(requestMock).toHaveBeenCalledWith('/community/posts/p1/like', {
      method: 'PUT',
    })
    expect(result).toEqual({ postId: 'p1', liked: true, likes: 3 })
  })

  it('unlikePost 走 DELETE 并归一化返回', async () => {
    requestMock.mockResolvedValue({ postId: 'p1', liked: false, likes: 2 })

    const result = await unlikePost('p1')

    expect(requestMock).toHaveBeenCalledWith('/community/posts/p1/like', {
      method: 'DELETE',
    })
    expect(result).toEqual({ postId: 'p1', liked: false, likes: 2 })
  })

  it('字段缺失时回落到安全默认值', async () => {
    requestMock.mockResolvedValue({})

    await expect(likePost('p2')).resolves.toEqual({
      postId: '',
      liked: false,
      likes: 0,
    })
  })

  it('80006 优先使用后端文案（区分帖子/评论），缺省时按动作兜底', () => {
    expect(
      describeCommunityError({ code: 80006, message: '评论当前不可点赞' }, '点赞'),
    ).toBe('评论当前不可点赞')
    expect(describeCommunityError({ code: 80006 }, '点赞')).toBe('当前内容不可点赞')
    expect(describeCommunityError({ code: 80006 })).toBe('当前内容不可评论')
  })
})

describe('社区 mock 数据源的点赞行为', () => {
  const LIST_PATH = '/api/v1/community/posts'
  const url = new URL('http://mock.local/api/v1/community/posts')
  const likePath = (id) => `/api/v1/community/posts/${id}/like`

  /** 取第一条已发布帖子与其当前点赞数（fixture 自带基数） */
  function firstPost() {
    const result = handleCommunityStoreRoute(LIST_PATH, 'GET', null, url)
    const item = result.data.list[0]
    return { id: item.id, baseLikes: item.likes }
  }

  it('点赞 / 取消点赞幂等，计数不会重复或为负', () => {
    const { id: postId, baseLikes } = firstPost()

    // 未点赞直接取消：计数保持不变
    const initial = handleCommunityStoreRoute(likePath(postId), 'DELETE', null, url)
    expect(initial.data).toEqual({ postId, liked: false, likes: baseLikes })

    const liked = handleCommunityStoreRoute(likePath(postId), 'PUT', null, url)
    expect(liked.data).toEqual({ postId, liked: true, likes: baseLikes + 1 })

    const likedAgain = handleCommunityStoreRoute(likePath(postId), 'PUT', null, url)
    expect(likedAgain.data).toEqual({ postId, liked: true, likes: baseLikes + 1 })

    const unliked = handleCommunityStoreRoute(likePath(postId), 'DELETE', null, url)
    expect(unliked.data).toEqual({ postId, liked: false, likes: baseLikes })

    const unlikedAgain = handleCommunityStoreRoute(
      likePath(postId),
      'DELETE',
      null,
      url,
    )
    expect(unlikedAgain.data).toEqual({ postId, liked: false, likes: baseLikes })
  })

  it('列表与详情都会带出 likedByMe', () => {
    const { id: postId, baseLikes } = firstPost()
    handleCommunityStoreRoute(likePath(postId), 'PUT', null, url)

    const list = handleCommunityStoreRoute(LIST_PATH, 'GET', null, url)
    const item = list.data.list.find((entry) => entry.id === postId)
    expect(item.likedByMe).toBe(true)
    expect(item.likes).toBe(baseLikes + 1)

    // 清理，避免影响其它用例
    handleCommunityStoreRoute(likePath(postId), 'DELETE', null, url)
  })

  it('待审帖子不可点赞，未知帖子返回 80001', () => {
    const pending = handleCommunityStoreRoute(
      likePath('mock-pending-post-001'),
      'PUT',
      null,
      url,
    )
    expect(pending.code).toBe(80006)

    const missing = handleCommunityStoreRoute(likePath('missing-post'), 'PUT', null, url)
    expect(missing.code).toBe(80001)
  })
})
