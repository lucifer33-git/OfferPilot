<template>
  <!-- 多维分布：维度缺失或该维度无数据时整块隐藏，不留空壳 -->
  <section v-if="modules.length" class="breakdowns" aria-label="岗位市场分布">
    <SectionHeader
      title="岗位市场分布"
      :description="denominatorText"
    />

    <div class="breakdowns__grid">
      <article
        v-for="module in modules"
        :key="module.key"
        class="surface-card breakdowns__module"
        :aria-label="module.title"
      >
        <header class="breakdowns__head">
          <h3 class="breakdowns__title">{{ module.title }}</h3>
          <span class="breakdowns__count">{{ module.items.length }} 项</span>
        </header>

        <ul class="breakdowns__list">
          <li v-for="item in module.items" :key="item.key" class="breakdowns__row">
            <div class="breakdowns__row-head">
              <span class="breakdowns__key" :title="item.key">{{ item.key }}</span>
              <span class="breakdowns__value">
                {{ countText(item) }}
                <span class="breakdowns__ratio">{{ ratioText(item) }}</span>
              </span>
            </div>

            <div class="breakdowns__track" role="presentation">
              <span class="breakdowns__bar" :style="{ width: barWidth(item) }" />
            </div>

            <!-- avg_salary_* 为 null 时显示来源未公开，不补 0 -->
            <p class="breakdowns__salary">{{ salaryText(item) }}</p>
          </li>
        </ul>

        <!-- TODO(api): 后端 breakdowns.skill 未提供要求等级（熟练/掌握/了解）拆分，暂不渲染等级条 -->
        <p v-if="module.key === 'skill'" class="breakdowns__todo">
          要求等级（熟练 / 掌握 / 了解）拆分待后端接口补充。
        </p>
      </article>
    </div>
  </section>
</template>

<script setup>
/**
 * 数据看板 · 多维岗位分布
 * -------------------------------------------------
 * 数据来自 `GET /dashboard` 的 `data.breakdowns`（经 api/market.js 归一化）：
 * - 占比直接读接口 `ratio`，不用 `job_count` 反算到别的分母；
 * - `avg_salary_*` 为 null 时显示「来源未公开」，绝不显示 0；
 * - 只有 `market_meta.dimensions` 声明且分组非空的维度才渲染；
 * - 不引入图表库，用 CSS 条形展示占比。
 */
import { computed } from 'vue'

import SectionHeader from '@/components/common/SectionHeader.vue'

const props = defineProps({
  breakdowns: { type: Object, default: () => ({}) },
  marketMeta: { type: Object, default: null },
})

/** 展示顺序与标题；skill 只取前 10（接口最多返回 30） */
const MODULES = [
  { key: 'job_type', title: '岗位类型分布' },
  { key: 'identity', title: '目标人群：实习 / 应届 / 社招' },
  { key: 'education', title: '学历分布' },
  { key: 'major', title: '专业分布' },
  { key: 'skill', title: '技能需求 Top 10', limit: 10 },
]

/** 后端声明当前快照可用维度（小写）；缺失时视为无可用维度，隐藏所有模块 */
const dimensions = computed(() => {
  const list = props.marketMeta?.dimensions
  return Array.isArray(list) ? list : []
})

const modules = computed(() =>
  MODULES.map((module) => {
    if (!dimensions.value.includes(module.key)) return null
    const all = props.breakdowns?.[module.key]
    if (!Array.isArray(all) || !all.length) return null
    return {
      ...module,
      items: module.limit ? all.slice(0, module.limit) : all,
    }
  }).filter(Boolean),
)

/** 占比分母由接口下发，仅用于说明文案，不参与占比计算 */
const denominatorText = computed(() => {
  const denominator = props.marketMeta?.denominator
  if (typeof denominator !== 'number' || !Number.isFinite(denominator)) return ''
  return `占比分母：${denominator.toLocaleString('zh-CN')} 个在招岗位`
})

function countText(item) {
  if (item.jobCount === null) return '岗位数未提供'
  return `${item.jobCount.toLocaleString('zh-CN')} 个岗位`
}

function ratioText(item) {
  if (item.ratio === null) return '占比未提供'
  return `${(item.ratio * 100).toFixed(1)}%`
}

/** 条形宽度只用接口 ratio；null 不画条，避免用其它分母算出的失真比例 */
function barWidth(item) {
  if (item.ratio === null) return '0%'
  return `${Math.min(Math.max(item.ratio, 0), 1) * 100}%`
}

function hasSalary(item) {
  return item.salaryMin !== null || item.salaryMax !== null
}

function salaryText(item) {
  if (!hasSalary(item)) return '来源未公开'
  if (item.salaryMin !== null && item.salaryMax !== null) {
    return `平均薪资 ${item.salaryMin}–${item.salaryMax} 元/月`
  }
  return `平均薪资 ${item.salaryMin ?? item.salaryMax} 元/月`
}
</script>

<style scoped>
.breakdowns {
  display: flex;
  flex-direction: column;
}

.breakdowns__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
}

.breakdowns__module {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  min-width: 0;
}

.breakdowns__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
}

.breakdowns__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.breakdowns__count {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.breakdowns__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.breakdowns__row {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.breakdowns__row-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
}

.breakdowns__key {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  color: var(--color-label);
}

.breakdowns__value {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--color-label-secondary);
}

.breakdowns__ratio {
  margin-left: var(--space-2);
  font-variant-numeric: tabular-nums;
  color: var(--color-label-tertiary);
}

.breakdowns__track {
  height: 4px;
  border-radius: var(--radius-pill);
  background-color: var(--color-fill-secondary);
  overflow: hidden;
}

.breakdowns__bar {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background-color: color-mix(in srgb, var(--color-accent) 55%, transparent);
}

.breakdowns__salary {
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
  overflow-wrap: anywhere;
}

.breakdowns__todo {
  margin-top: var(--space-1);
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .breakdowns__grid {
    grid-template-columns: 1fr;
  }
}
</style>
