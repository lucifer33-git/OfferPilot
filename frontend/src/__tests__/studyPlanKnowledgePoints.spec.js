import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import KnowledgePointCard from '@/views/studyplan_page/components/KnowledgePointCard.vue'
import { normalizeKnowledgePoint } from '@/api/studyPlans'

const POINT = normalizeKnowledgePoint({
  id: 'kp-1',
  title: '会计恒等式与借贷记账方向',
  category: 'concept',
  summary:
    '会计恒等式是资产等于负债加所有者权益，它约束了资产负债表在任一报表日的平衡关系。判断分录时先确认业务影响的两类账户，再分别写出借贷方向，最后检查借贷金额是否相等。',
  key_points: ['资产 = 负债 + 所有者权益', '资产增加记借方', '负债增加记贷方'],
  exercises: [
    {
      question: '用会计恒等式解释一笔赊购业务对报表的影响。',
      answer: '资产与负债同时增加，恒等式仍然平衡。',
      explanation: '赊购使存货增加、应付账款增加，两侧同增同额。',
      difficulty: 'basic',
    },
    {
      question: '试算平衡不平，你会优先排查哪些问题？',
      answer: '漏记、重记、方向写反与金额抄错。',
      explanation: '这四类错误会破坏借贷合计相等。',
      difficulty: 'medium',
    },
  ],
  source_hint: '会计学原理：借贷记账法',
  skill_name: '会计',
  priority: 'HIGH',
  status: 'TODO',
})

describe('normalizeKnowledgePoint', () => {
  it('maps category / difficulty labels and keeps knowledge point fields', () => {
    expect(POINT.category).toBe('concept')
    expect(POINT.categoryLabel).toBe('概念理解')
    expect(POINT.keyPoints).toHaveLength(3)
    expect(POINT.exercises).toHaveLength(2)
    expect(POINT.exercises[1].difficultyLabel).toBe('进阶')
    expect(POINT.sourceHint).toBe('会计学原理：借贷记账法')
    expect(POINT.needsRebuild).toBe(false)
    expect(POINT).not.toHaveProperty('hours')
    expect(POINT).not.toHaveProperty('weekIndex')
  })

  it('keeps legacy description data renderable without duration fields', () => {
    const legacy = normalizeKnowledgePoint({
      id: 'old-1',
      title: '阶段 1：HTML 基础',
      description: '旧版段落描述，没有知识点总结字段。',
      estimated_hours: 6,
      week_index: 1,
      status: 'TODO',
    })
    expect(legacy.category).toBe('concept')
    expect(legacy.summary).toBe('旧版段落描述，没有知识点总结字段。')
    expect(legacy.keyPoints).toEqual([])
    expect(legacy.exercises).toEqual([])
    expect(legacy.needsRebuild).toBe(true)
    expect(legacy).not.toHaveProperty('hours')
  })

  it('drops exercises without a question and falls back to basic difficulty', () => {
    const normalized = normalizeKnowledgePoint({
      title: '测试知识点',
      summary: '总结',
      exercises: [{ question: '', answer: 'x' }, { question: '题干', difficulty: 'unknown' }],
    })
    expect(normalized.exercises).toHaveLength(1)
    expect(normalized.exercises[0].difficulty).toBe('basic')
    expect(normalized.exercises[0].difficultyLabel).toBe('基础')
  })
})

describe('KnowledgePointCard', () => {
  it('renders title, category tag and collapsed key points', async () => {
    const wrapper = mount(KnowledgePointCard, { props: { point: POINT } })
    expect(wrapper.get('[data-test="kp-title"]').text()).toBe('会计恒等式与借贷记账方向')
    expect(wrapper.get('[data-test="kp-category"]').text()).toBe('概念理解')
    expect(wrapper.findAll('.kp-card__point-list li')).toHaveLength(3)
    expect(wrapper.get('.kp-card__point-list').isVisible()).toBe(false)

    await wrapper.get('[data-test="points-toggle"]').trigger('click')
    expect(wrapper.get('[data-test="points-toggle"]').attributes('aria-expanded')).toBe('true')
    expect(wrapper.get('.kp-card__point-list').attributes('style') || '').not.toContain(
      'display: none',
    )
  })

  it('reveals and hides exercise answers on click', async () => {
    const wrapper = mount(KnowledgePointCard, { props: { point: POINT } })
    const toggles = wrapper.findAll('[data-test="answer-toggle"]')
    expect(toggles).toHaveLength(2)
    expect(toggles[0].text()).toBe('查看答案解析')
    expect(wrapper.findAll('[data-test="answer-panel"]')[0].isVisible()).toBe(false)

    await toggles[0].trigger('click')
    expect(wrapper.get('[data-test="answer-toggle"]').attributes('aria-expanded')).toBe('true')
    expect(wrapper.findAll('[data-test="answer-panel"]')[0].attributes('style') || '').not.toContain(
      'display: none',
    )
    expect(wrapper.get('[data-test="answer-toggle"]').text()).toBe('收起答案解析')
    expect(wrapper.text()).toContain('资产与负债同时增加')

    await wrapper.get('[data-test="answer-toggle"]').trigger('click')
    expect(wrapper.findAll('[data-test="answer-panel"]')[0].attributes('style')).toContain(
      'display: none',
    )
  })

  it('shows an empty state for legacy points without exercises', () => {
    const legacy = normalizeKnowledgePoint({ title: '旧知识点', description: '旧描述' })
    const wrapper = mount(KnowledgePointCard, { props: { point: legacy } })
    expect(wrapper.text()).toContain('该知识点暂无练习题')
    expect(wrapper.find('[data-test="points-toggle"]').exists()).toBe(false)
  })

  it('prompts rebuild for legacy tasks without key points', () => {
    const legacy = normalizeKnowledgePoint({
      id: '50610010',
      title: '阶段 2：项目复盘与量化改写（4 小时）',
      description: '完成一次项目复盘，并把经历改写成可量化的结果。',
      estimated_hours: 4,
      status: 'TODO',
    })
    const wrapper = mount(KnowledgePointCard, { props: { point: legacy } })
    const notice = wrapper.get('[data-test="kp-rebuild"]')
    expect(notice.text()).toContain('旧版学习计划')
    expect(notice.text()).toContain('重新生成')
  })
})
