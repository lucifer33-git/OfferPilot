import { beforeEach, describe, expect, it, vi } from 'vitest'

const { requestMock } = vi.hoisted(() => ({ requestMock: vi.fn() }))

vi.mock('@/api/client', () => ({ request: requestMock }))

import { fetchCities } from '@/api/meta'
import chinaCitiesFixture from '@/mocks/fixtures/china-cities.json'
import { filterCities, isKnownCity, normalizeCityText, resolveCityName } from '@/utils/city'

const CITY_SET = new Set(['上海', '杭州', '恩施土家族苗族自治州', '香港', '昆山'])

describe('城市输入归一化与预校验', () => {
  it('去首尾空白并压缩连续空格', () => {
    expect(normalizeCityText(' 上海 ')).toBe('上海')
    expect(normalizeCityText('上  海')).toBe('上 海')
    expect(normalizeCityText(null)).toBe('')
  })

  it('接受名单内名称、可选「市」后缀与港澳别名', () => {
    expect(resolveCityName('上海', CITY_SET)).toBe('上海')
    expect(resolveCityName('杭州市', CITY_SET)).toBe('杭州')
    expect(resolveCityName(' 杭州市 ', CITY_SET)).toBe('杭州')
    expect(resolveCityName('恩施土家族苗族自治州', CITY_SET)).toBe(
      '恩施土家族苗族自治州',
    )
    expect(resolveCityName('香港特别行政区', CITY_SET)).toBe('香港')
    expect(resolveCityName('昆山市', CITY_SET)).toBe('昆山')
  })

  it('名单外名称与空输入返回空字符串', () => {
    expect(resolveCityName('纽约', CITY_SET)).toBe('')
    expect(resolveCityName('北京上海', CITY_SET)).toBe('')
    expect(resolveCityName('广阳区', CITY_SET)).toBe('')
    expect(resolveCityName('', CITY_SET)).toBe('')
    expect(isKnownCity('纽约', CITY_SET)).toBe(false)
    expect(isKnownCity('上海', CITY_SET)).toBe(true)
  })

  it('自动补全前缀优先、最多 20 条', () => {
    expect(filterCities(['上海', '上饶', '杭州', '海口'], '上')).toEqual(['上海', '上饶'])
    expect(filterCities(['上海', '杭州'], '杭')).toEqual(['杭州'])
    expect(filterCities(['上海'], '')).toEqual([])

    const many = Array.from({ length: 30 }, (_, index) => `城市${index}`)
    expect(filterCities(many, '城市')).toHaveLength(20)
  })
})

describe('城市名单数据', () => {
  it('mock 名单与后端口径一致（724 条、排序、包含常见城市）', () => {
    const { cities } = chinaCitiesFixture
    expect(cities).toHaveLength(724)
    expect(cities).toEqual([...cities].sort())
    for (const name of ['上海', '杭州', '恩施土家族苗族自治州', '香港', '昆山']) {
      expect(cities).toContain(name)
    }
    expect(cities).not.toContain('纽约')
  })
})

describe('参考数据接口适配层', () => {
  beforeEach(() => {
    requestMock.mockReset()
  })

  it('fetchCities 映射 cities 与 source_note', async () => {
    requestMock.mockResolvedValue({
      cities: ['上海', '杭州'],
      count: 2,
      source_note: '示例来源',
    })

    const result = await fetchCities()

    expect(requestMock).toHaveBeenCalledWith('/meta/cities')
    expect(result).toEqual({ cities: ['上海', '杭州'], sourceNote: '示例来源' })
  })

  it('非法响应回落为空列表', async () => {
    requestMock.mockResolvedValue({})

    await expect(fetchCities()).resolves.toEqual({ cities: [], sourceNote: '' })
  })
})
