/**
 * 生成来源 / 模板降级识别
 * -------------------------------------------------
 * 后端在模型调用失败时会回退到固定模板正文，不同接口暴露的字段不完全一致：
 * - 报告：`generator = { mode, source, degraded, degrade_reason }`，正文里可能带
 *   `content.is_placeholder` / `content.generated_by`，但响应顶层没有 `generated_by`；
 * - 学习规划：顶层 `generated_by`（rule-based / llm / precomputed）+ `generator`，
 *   没有 `is_placeholder`。
 *
 * 这里统一兼容多字段读取，页面只消费 `isTemplate`，不直接判断后端字段名。
 */

const TEMPLATE_VALUES = new Set(['template', 'rule', 'rule-based', 'rule_based'])
const TEMPLATE_SOURCE_PATTERN = /规则模板|模板/

function firstDefined(...values) {
  return values.find((value) => value !== undefined && value !== null)
}

function asBoolean(value) {
  return value === true || value === 'true'
}

/**
 * @param {object} raw 后端响应对象（报告或学习规划）
 * @returns {{ isTemplate: boolean, generatedBy: string, source: string, degraded: boolean, degradeReason: string }}
 */
export function resolveTemplateInfo(raw) {
  const source = raw && typeof raw === 'object' ? raw : {}
  const generator =
    source.generator && typeof source.generator === 'object' ? source.generator : {}
  const content = source.content && typeof source.content === 'object' ? source.content : {}

  const generatedBy = String(
    firstDefined(
      source.generated_by,
      source.generatedBy,
      content.generated_by,
      content.generatedBy,
    ) || '',
  )
    .trim()
    .toLowerCase()

  const isPlaceholder = asBoolean(
    firstDefined(
      source.is_placeholder,
      source.isPlaceholder,
      content.is_placeholder,
      content.isPlaceholder,
    ),
  )

  const sourceLabel = String(firstDefined(generator.source, generator.sourceLabel) || '').trim()
  const degraded = asBoolean(generator.degraded)

  const isTemplate =
    isPlaceholder ||
    degraded ||
    TEMPLATE_VALUES.has(generatedBy) ||
    TEMPLATE_SOURCE_PATTERN.test(sourceLabel)

  return {
    isTemplate,
    generatedBy,
    source: sourceLabel,
    degraded,
    degradeReason: String(
      firstDefined(generator.degrade_reason, generator.degradeReason) || '',
    ),
  }
}
