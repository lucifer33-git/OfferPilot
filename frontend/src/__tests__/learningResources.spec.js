import { describe, it, expect } from 'vitest'

import {
  describeImportError,
  isAdminUser,
  isAllowedCategory,
  normalizeRecommendationList,
  normalizeResource,
} from '../api/learningResources'

describe('资源归一化', () => {
  it('保留两个求职方向与四个公共课方向', () => {
    expect(isAllowedCategory('计算机类')).toBe(true)
    expect(isAllowedCategory('金融/财会类')).toBe(true)
    expect(isAllowedCategory('英语语法')).toBe(true)
    expect(isAllowedCategory('高等数学')).toBe(true)
    expect(isAllowedCategory('线性代数')).toBe(true)
    expect(isAllowedCategory('概率论与数理统计')).toBe(true)
    expect(isAllowedCategory('学习路线')).toBe(false)
    expect(normalizeResource({ id: 'x', title: 'x', category: '学习路线' })).toBeNull()
  })

  it('后端枚举分类归一为中文类目', () => {
    expect(normalizeResource({ id: 'x', title: 'x', category: 'MATH_CALCULUS' }).category).toBe(
      '高等数学',
    )
    expect(
      normalizeResource({ id: 'y', title: 'y', category: 'MATH_PROB_STATS' }).category,
    ).toBe('概率论与数理统计')
  })

  it('兼容 body/content 字段并标记外部来源', () => {
    const resource = normalizeResource({
      id: 7,
      title: '外部文章',
      category: '计算机类',
      body: '# 正文',
      source_url: 'https://example.com/post',
      source_type: 'EXTERNAL',
      duration_minutes: 12,
    })

    expect(resource).toMatchObject({
      id: '7',
      category: '计算机类',
      bodyMarkdown: '# 正文',
      isExternal: true,
      sourceDomain: 'example.com',
      durationMinutes: 12,
    })
  })

  it('推荐列表无匹配时返回空数组', () => {
    expect(normalizeRecommendationList({ items: [] }).items).toEqual([])
  })
})

describe('导入失败原因', () => {
  it('按错误码映射四类可读原因', () => {
    expect(describeImportError({ code: 70014 }).title).toBe('地址不合法')
    expect(describeImportError({ code: 70015 }).title).toBe('目标站点拒绝抓取')
    expect(describeImportError({ code: 70016 }).title).toBe('抓取超时')
    expect(describeImportError({ code: 70017 }).title).toBe('内容过大')
  })

  it('未知错误保留服务端 message，而不是改写为网络错误', () => {
    expect(describeImportError({ code: 599, message: '正文解析失败' }).title).toBe('正文解析失败')
  })

  it('管理员鉴权失败映射为需要管理员权限，不显示成网络错误', () => {
    expect(describeImportError({ code: 20008, message: '仅管理员可执行该操作' })).toMatchObject({
      kind: 'admin_required',
      title: '需要管理员权限',
    })
    expect(describeImportError({ code: 403 }).title).toBe('需要管理员权限')
  })
})

describe('管理员角色判断', () => {
  it('只认 role=ADMIN，status 不参与角色判断', () => {
    expect(isAdminUser({ role: 'ADMIN' })).toBe(true)
    expect(isAdminUser({ role: 'USER', status: 'ADMIN' })).toBe(false)
    expect(isAdminUser({ status: 'ADMIN' })).toBe(false)
    expect(isAdminUser(null)).toBe(false)
  })
})
