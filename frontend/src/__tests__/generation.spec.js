import { describe, it, expect } from 'vitest'

import { resolveTemplateInfo } from '../utils/generation'

describe('模板降级识别', () => {
  it('识别报告与学习规划的多种标记字段', () => {
    expect(resolveTemplateInfo({ generated_by: 'template' }).isTemplate).toBe(true)
    expect(resolveTemplateInfo({ generated_by: 'rule-based' }).isTemplate).toBe(true)
    expect(resolveTemplateInfo({ content: { is_placeholder: true } }).isTemplate).toBe(true)
    expect(
      resolveTemplateInfo({ generator: { source: '规则模板', degraded: true } }).isTemplate,
    ).toBe(true)
  })

  it('模型正常生成时不显示模板标识', () => {
    expect(
      resolveTemplateInfo({ generated_by: 'llm', generator: { source: '实时模型' } }).isTemplate,
    ).toBe(false)
    expect(
      resolveTemplateInfo({ generated_by: 'precomputed', generator: { source: '实时模型' } })
        .isTemplate,
    ).toBe(false)
    expect(resolveTemplateInfo({}).isTemplate).toBe(false)
    expect(resolveTemplateInfo(null).isTemplate).toBe(false)
  })

  it('保留降级原因，便于 hover 或后续展示', () => {
    expect(
      resolveTemplateInfo({
        generator: { source: '规则模板', degraded: true, degrade_reason: '模型超时' },
      }).degradeReason,
    ).toBe('模型超时')
  })
})
