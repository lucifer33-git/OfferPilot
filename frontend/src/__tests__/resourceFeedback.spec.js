import { afterAll, beforeAll, describe, expect, it } from 'vitest'

import { normalizeRecommendationList } from '@/api/learningResources'
import { submitResourceRequest } from '@/api/resourceFeedback'
import { installMockFetch } from '@/mocks/index'

let uninstall = () => {}

beforeAll(() => {
  uninstall = installMockFetch()
})

afterAll(() => uninstall())

describe('推荐资源归一化', () => {
  it('保留命中技能，并生成可解释的推荐理由', () => {
    const result = normalizeRecommendationList({
      items: [
        {
          resource: {
            id: 'res-1',
            title: '前端工程化实践',
            category: '计算机类',
            tags: ['前端', '工程化'],
          },
          matched_skills: ['前端', '工程化'],
          score: 2,
        },
      ],
    })

    expect(result.items).toHaveLength(1)
    expect(result.items[0].matchedSkills).toEqual(['前端', '工程化'])
    expect(result.items[0].matchReason).toContain('前端')
  })
})

describe('资源需求反馈（mock 适配层）', () => {
  it('未填写岗位时返回可读原因', async () => {
    await expect(submitResourceRequest({ targetTitle: '  ' })).rejects.toThrow('请填写目标岗位方向')
  })

  it('提交成功返回回执编号，同方向重复提交被拒绝', async () => {
    const receipt = await submitResourceRequest({
      targetTitle: '前端开发工程师',
      note: '想看前端工程化的实战项目',
    })
    expect(receipt.id).toMatch(/^req-/)

    await expect(
      submitResourceRequest({ targetTitle: '前端开发工程师' }),
    ).rejects.toThrow('已提交过需求')
  })
})
