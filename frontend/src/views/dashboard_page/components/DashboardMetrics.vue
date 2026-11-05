<template>
  <section class="metrics" aria-label="岗位市场统计">
    <div v-if="loading" class="metrics__loading surface-card">
      <el-skeleton :rows="2" animated />
    </div>

    <dl v-else class="metrics__grid">
      <div v-for="item in items" :key="item.key" class="surface-card metrics__item">
        <dt class="metrics__label">{{ item.label }}</dt>
        <dd class="metrics__value">
          {{ item.value }}<span v-if="item.suffix" class="metrics__suffix">{{ item.suffix }}</span>
        </dd>
      </div>
    </dl>
  </section>
</template>

<script setup>
/**
 * 看板指标卡
 * -------------------------------------------------
 * 指标全部来自 `GET /dashboard` 的 metrics，经归一化后传入：
 * - 数值缺失显示「数据待更新」，不显示 0；
 * - 平均薪资缺失显示「来源未公开」，不估算。
 */
import { computed } from 'vue'

const props = defineProps({
  metrics: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})

function formatCount(value, unit) {
  if (value === null || value === undefined) return { value: '数据待更新', suffix: '' }
  return { value: value.toLocaleString('zh-CN'), suffix: unit }
}

const items = computed(() => {
  const metrics = props.metrics || {}
  return [
    { key: 'jobs', label: '在招岗位', ...formatCount(metrics.publishedJobs, '个') },
    { key: 'cities', label: '覆盖城市', ...formatCount(metrics.cities, '个') },
    { key: 'skills', label: '技能标签', ...formatCount(metrics.skills, '个') },
    {
      key: 'salary',
      label: '平均薪资',
      value: metrics.averageSalary === null || metrics.averageSalary === undefined
        ? '来源未公开'
        : `约 ${Math.round(metrics.averageSalary / 1000)}K`,
      suffix: '',
    },
  ]
})
</script>

<style scoped>
.metrics__loading {
  padding: var(--space-3);
}

.metrics__grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-3);
  margin: 0;
}

.metrics__item {
  padding: var(--space-3);
}

.metrics__label {
  font-size: 13px;
  color: var(--color-label-secondary);
}

.metrics__value {
  margin: var(--space-1) 0 0;
  font-size: 26px;
  line-height: 34px;
  font-weight: 600;
  color: var(--color-label);
  overflow-wrap: anywhere;
}

.metrics__suffix {
  margin-left: 2px;
  font-size: 12px;
  font-weight: 400;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .metrics__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767px) {
  .metrics__grid {
    grid-template-columns: 1fr;
  }
}
</style>
