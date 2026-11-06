<template>
  <!-- 多维分布：环形图展示类型/人群/学历，横向条形展示专业/技能；空维度整块隐藏 -->
  <section
    v-if="donutModules.length || barModules.length"
    class="breakdowns"
    aria-label="岗位市场分布"
  >
    <SectionHeader title="岗位市场分布" :description="denominatorText" />

    <div v-if="donutModules.length" class="breakdowns__donuts">
      <article
        v-for="module in donutModules"
        :key="module.key"
        class="surface-card breakdowns__module"
        :aria-label="module.title"
      >
        <header class="breakdowns__head">
          <h3 class="breakdowns__title">{{ module.title }}</h3>
          <span class="breakdowns__count">{{ module.items.length }} 项</span>
        </header>
        <DashboardDonut :items="module.items" />
      </article>
    </div>

    <div v-if="barModules.length" class="breakdowns__bars-grid">
      <article
        v-for="module in barModules"
        :key="module.key"
        class="surface-card breakdowns__module"
        :aria-label="module.title"
      >
        <header class="breakdowns__head">
          <h3 class="breakdowns__title">{{ module.title }}</h3>
          <span class="breakdowns__count">{{ module.items.length }} 项</span>
        </header>

        <ul class="breakdowns__bars">
          <li
            v-for="item in module.items"
            :key="item.key"
            class="breakdowns__row"
            :class="{ 'is-zero': item.jobCount === 0 }"
          >
            <span class="breakdowns__key" :title="item.key">{{ item.key }}</span>
            <div class="breakdowns__track" role="presentation">
              <span class="breakdowns__bar" :style="{ width: barWidth(item) }" />
            </div>
            <span class="breakdowns__value">
              {{ countText(item) }}
              <span class="breakdowns__ratio">{{ ratioText(item) }}</span>
            </span>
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
 * - 岗位类型 / 目标人群 / 学历 → 手写 SVG 环形图（DashboardDonut）；
 * - 专业 / 技能 Top 10 → 横向条形图；
 * - 占比直接读接口 `ratio`，不用 `job_count` 反算；
 * - 分组项不再逐条展示薪资；薪资缺失只在页面口径区统一说明一次；
 * - 只有 `market_meta.dimensions` 声明且分组非空的维度才渲染，空维度整块隐藏。
 */
import { computed } from 'vue'

import SectionHeader from '@/components/common/SectionHeader.vue'
import DashboardDonut from './DashboardDonut.vue'

const props = defineProps({
  breakdowns: { type: Object, default: () => ({}) },
  marketMeta: { type: Object, default: null },
})

/** 展示顺序与标题；skill 只取前 10（接口最多返回 30） */
const MODULES = [
  { key: 'job_type', title: '岗位类型分布', chart: 'donut' },
  { key: 'identity', title: '目标人群：实习 / 应届 / 社招', chart: 'donut' },
  { key: 'education', title: '学历分布', chart: 'donut' },
  { key: 'major', title: '专业分布', chart: 'bar' },
  { key: 'skill', title: '技能需求 Top 10', chart: 'bar', limit: 10 },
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

const donutModules = computed(() => modules.value.filter((module) => module.chart === 'donut'))
const barModules = computed(() => modules.value.filter((module) => module.chart === 'bar'))

/** 占比分母由接口下发，仅用于说明文案，不参与占比计算 */
const denominatorText = computed(() => {
  const denominator = props.marketMeta?.denominator
  if (typeof denominator !== 'number' || !Number.isFinite(denominator)) return ''
  return `占比分母：${denominator.toLocaleString('zh-CN')} 个在招岗位`
})

function countText(item) {
  if (item.jobCount === null) return '数量未提供'
  return `${item.jobCount.toLocaleString('zh-CN')} 个`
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
</script>

<style scoped>
.breakdowns {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.breakdowns__donuts,
.breakdowns__bars-grid {
  display: grid;
  gap: var(--space-3);
}

.breakdowns__donuts {
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
}

.breakdowns__bars-grid {
  grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
}

.breakdowns__module {
  padding: var(--space-4);
}

.breakdowns__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}

.breakdowns__title {
  font-size: 15px;
  line-height: 20px;
  font-weight: 600;
  color: var(--color-label);
}

.breakdowns__count {
  font-size: 11px;
  color: var(--color-label-tertiary);
  white-space: nowrap;
}

.breakdowns__bars {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.breakdowns__row {
  display: grid;
  grid-template-columns: minmax(64px, 108px) minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  line-height: 18px;
}

.breakdowns__key {
  overflow: hidden;
  color: var(--color-label);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.breakdowns__track {
  height: 8px;
  border-radius: var(--radius-pill);
  background-color: var(--color-fill);
  overflow: hidden;
}

.breakdowns__bar {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background-color: color-mix(in srgb, var(--color-accent) 82%, var(--color-label-secondary));
}

.breakdowns__value {
  color: var(--color-label-secondary);
  white-space: nowrap;
}

.breakdowns__ratio {
  margin-left: 4px;
  color: var(--color-label-tertiary);
}

/* 0 值保留行列，仅弱化条形与文字 */
.breakdowns__row.is-zero .breakdowns__key,
.breakdowns__row.is-zero .breakdowns__value {
  color: var(--color-label-tertiary);
}

.breakdowns__row.is-zero .breakdowns__bar {
  background-color: var(--color-label-quaternary);
}

.breakdowns__todo {
  margin-top: var(--space-3);
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .breakdowns__row {
    grid-template-columns: minmax(64px, 96px) minmax(0, 1fr) auto;
  }
}
</style>
