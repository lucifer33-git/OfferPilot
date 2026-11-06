<template>
  <div class="donut">
    <!-- 手写 SVG 环形图：只用现有强调色阶派生的深浅，不引入图表库 -->
    <svg class="donut__chart" viewBox="0 0 120 120" role="img" :aria-label="ariaLabel">
      <circle class="donut__track" cx="60" cy="60" r="46" />
      <circle
        v-for="segment in segments"
        :key="segment.key"
        class="donut__arc"
        cx="60"
        cy="60"
        r="46"
        :stroke="segment.color"
        :stroke-dasharray="`${segment.dash} ${circumference}`"
        :stroke-dashoffset="-segment.offset"
        transform="rotate(-90 60 60)"
      />
      <text x="60" y="57" text-anchor="middle" class="donut__total">{{ totalText }}</text>
      <text x="60" y="74" text-anchor="middle" class="donut__unit">总岗位</text>
    </svg>

    <ul class="donut__legend">
      <li
        v-for="segment in segments"
        :key="segment.key"
        class="donut__legend-item"
        :class="{ 'is-zero': segment.count === 0 }"
      >
        <span class="donut__dot" :style="{ backgroundColor: segment.color }" />
        <span class="donut__name" :title="segment.key">{{ segment.key }}</span>
        <span class="donut__value">
          {{ countText(segment) }}
          <span class="donut__ratio">{{ ratioText(segment) }}</span>
        </span>
      </li>
    </ul>
  </div>
</template>

<script setup>
/**
 * 看板 · 环形占比图（手写 SVG，无图表库）
 * -------------------------------------------------
 * - 弧长只按接口 `ratio` 计算，不拿 `job_count` 反算；
 * - 圆心显示该维度总量（各分项 `job_count` 之和）；
 * - 图例始终保留名称、数量、百分比，图形不是唯一信息载体；
 * - 0 值分项保留在图例中，仅弱化视觉；
 * - 颜色用 `color-mix` 从现有 `--color-accent` 派生的深浅阶，深色模式自动跟随令牌。
 */
import { computed } from 'vue'

const props = defineProps({
  items: { type: Array, default: () => [] },
})

const RADIUS = 46
const circumference = 2 * Math.PI * RADIUS
/** 相邻弧之间留出的间隙（px），避免相近色阶在视觉上黏成一片 */
const ARC_GAP = 2
/** 强调色的深浅阶：100% 强调色 → 逐步混入二级字色，避免新增色板 */
const SHADES = [100, 68, 45, 30, 20, 13, 8, 5]

const total = computed(() =>
  props.items.reduce((sum, item) => sum + (typeof item.jobCount === 'number' ? item.jobCount : 0), 0),
)

const hasCount = computed(() => props.items.some((item) => typeof item.jobCount === 'number'))

const totalText = computed(() => (hasCount.value ? total.value.toLocaleString('zh-CN') : '—'))

const ariaLabel = computed(
  () => `环形占比图，共 ${totalText.value} 个岗位，包含 ${props.items.length} 个分类`,
)

const segments = computed(() => {
  let offset = 0
  return props.items.map((item, index) => {
    // 缺失 ratio 时不画弧，图例标注「占比未提供」
    const ratio = typeof item.ratio === 'number' ? Math.min(Math.max(item.ratio, 0), 1) : null
    const advance = (ratio || 0) * circumference
    // 极小分项不再扣间隙，否则会被压到不可见
    const dash = advance > ARC_GAP + 1 ? advance - ARC_GAP : advance
    const segment = {
      key: item.key,
      count: item.jobCount,
      ratio,
      dash,
      offset,
      color: `color-mix(in srgb, var(--color-accent) ${SHADES[index % SHADES.length]}%, var(--color-label-secondary))`,
    }
    offset += advance
    return segment
  })
})

function countText(segment) {
  if (typeof segment.count !== 'number') return '数量未提供'
  return `${segment.count.toLocaleString('zh-CN')} 个`
}

function ratioText(segment) {
  if (segment.ratio === null) return '占比未提供'
  return `${(segment.ratio * 100).toFixed(1)}%`
}
</script>

<style scoped>
.donut {
  display: flex;
  align-items: center;
  gap: var(--space-4);
}

.donut__chart {
  flex: none;
  width: 132px;
  height: 132px;
}

.donut__track {
  fill: none;
  stroke: var(--color-fill);
  stroke-width: 12;
}

.donut__arc {
  fill: none;
  stroke-width: 12;
  stroke-linecap: butt;
}

.donut__total {
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 600;
  fill: var(--color-label);
}

.donut__unit {
  font-size: 10px;
  fill: var(--color-label-tertiary);
}

.donut__legend {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.donut__legend-item {
  display: grid;
  grid-template-columns: 8px minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  line-height: 18px;
}

.donut__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.donut__name {
  overflow: hidden;
  color: var(--color-label);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.donut__value {
  color: var(--color-label-secondary);
  white-space: nowrap;
}

.donut__ratio {
  margin-left: 4px;
  color: var(--color-label-tertiary);
}

/* 0 值：保留名称与数字，只弱化，不隐藏 */
.donut__legend-item.is-zero .donut__dot {
  opacity: 0.3;
}

.donut__legend-item.is-zero .donut__name,
.donut__legend-item.is-zero .donut__value {
  color: var(--color-label-tertiary);
}

@media (max-width: 480px) {
  .donut {
    flex-direction: column;
    align-items: stretch;
  }

  .donut__chart {
    align-self: center;
  }
}
</style>
