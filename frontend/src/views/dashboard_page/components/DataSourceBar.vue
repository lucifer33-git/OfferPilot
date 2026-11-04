<template>
  <!-- 数据来源信息条：统计口径透明化，字段缺失时不做推测 -->
  <section class="surface-card source" aria-label="数据来源">
    <template v-if="source">
      <div class="source__item">
        <span class="source__label">样本量</span>
        <span class="source__value">{{ sampleSizeText }}</span>
      </div>
      <div class="source__item">
        <span class="source__label">采集时间</span>
        <span class="source__value">{{ source.collectedAt || '数据待更新' }}</span>
      </div>
      <div class="source__item source__item--desc">
        <span class="source__label">来源说明</span>
        <span class="source__value">{{ source.description || '数据待更新' }}</span>
      </div>
    </template>

    <p v-else class="source__empty">
      <span class="source__label">数据来源</span>
      <span class="source__value">数据待更新</span>
    </p>
  </section>
</template>

<script setup>
/**
 * 数据看板 · 数据来源信息条
 * -------------------------------------------------
 * 只展示接口返回的 source 字段（样本量 / 采集时间 / 来源说明）；
 * 没有该字段时显示「数据待更新」，不编造采集口径。
 */
import { computed } from 'vue'

const props = defineProps({
  source: { type: Object, default: null },
})

const sampleSizeText = computed(() => {
  const size = props.source?.sampleSize
  return Number.isFinite(size) ? `${size} 条` : '数据待更新'
})
</script>

<style scoped>
.source {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-4);
  padding: var(--space-2) var(--space-4);
  font-size: 12px;
  line-height: 18px;
}

.source__item {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.source__item--desc {
  flex: 1 1 320px;
}

.source__label {
  flex-shrink: 0;
  color: var(--color-label-tertiary);
}

.source__value {
  color: var(--color-label-secondary);
  overflow-wrap: anywhere;
}

.source__empty {
  display: flex;
  align-items: baseline;
  gap: 6px;
}
</style>
