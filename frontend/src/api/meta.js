/**
 * 参考数据接口（`/api/v1/meta/**`）
 * -------------------------------------------------
 * 目前只有中国城市名单：用于个人资料的城市自动补全与提交前预校验。
 * 名单一天内不会变化，模块内缓存一次，避免每次打开资料页都请求。
 */
import { request } from './client'

let citiesPromise = null

export async function fetchCities() {
  const data = await request('/meta/cities')
  const cities = Array.isArray(data?.cities)
    ? data.cities.filter((item) => typeof item === 'string' && item)
    : []
  return { cities, sourceNote: data?.source_note || '' }
}

/** 带缓存的名单读取；失败时清空缓存，下次重试 */
export function getCities() {
  if (!citiesPromise) {
    citiesPromise = fetchCities().catch((error) => {
      citiesPromise = null
      throw error
    })
  }
  return citiesPromise
}
