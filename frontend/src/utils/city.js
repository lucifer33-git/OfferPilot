/**
 * 城市输入归一化与客户端预校验
 * -------------------------------------------------
 * 名单来自 `GET /api/v1/meta/cities`（服务端为准）；
 * 这里只负责去空白、常见别名、去掉可选「市」后缀，并过滤自动补全候选。
 * 名单未加载时调用方应跳过预校验，由服务端 `422 / 10011` 兜底。
 */

const CITY_ALIASES = {
  中国香港: '香港',
  香港特别行政区: '香港',
  中国澳门: '澳门',
  澳门特别行政区: '澳门',
}

export function normalizeCityText(raw) {
  return String(raw ?? '')
    .trim()
    .replace(/\s+/g, ' ')
}

/**
 * 返回名单中的规范城市名；空输入返回 ''，非法输入也返回 ''。
 * @param {string} raw 用户输入
 * @param {Set<string>} citySet 城市名单集合
 */
export function resolveCityName(raw, citySet) {
  const text = normalizeCityText(raw)
  if (!text) return ''
  const name = CITY_ALIASES[text] || text
  if (citySet?.has?.(name)) return name
  if (name.endsWith('市') && citySet?.has?.(name.slice(0, -1))) {
    return name.slice(0, -1)
  }
  return ''
}

export function isKnownCity(raw, citySet) {
  return Boolean(resolveCityName(raw, citySet))
}

/**
 * 自动补全候选：前缀匹配优先，其次包含匹配；最多 `limit` 条。
 * @param {string[]} names 全量城市名单
 * @param {string} query 当前输入
 * @param {number} limit 最多返回条数
 */
export function filterCities(names, query, limit = 20) {
  const keyword = normalizeCityText(query)
  if (!keyword) return []

  const prefix = []
  const contains = []
  for (const name of names || []) {
    if (name === keyword) prefix.unshift(name)
    else if (name.startsWith(keyword)) prefix.push(name)
    else if (name.includes(keyword)) contains.push(name)
  }

  return [...new Set([...prefix, ...contains])].slice(0, limit)
}
