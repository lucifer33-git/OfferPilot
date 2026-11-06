<template>
  <!-- 数据来源信息条：统计口径透明化，字段缺失时不做推测 -->
  <section class="surface-card source" aria-label="数据来源">
    <template v-if="source && source.available">
      <p class="source__headline">{{ source.description }}</p>
      <p class="source__caveat">{{ source.caveat }}</p>
      <!-- source_note 也来自接口；未返回时不占位 -->
      <p v-if="source.sourceNote" class="source__note">{{ source.sourceNote }}</p>
      <p class="source__salary">{{ source.salaryNote }}</p>
    </template>

    <p v-else class="source__empty">
      <span class="source__label">数据来源</span>
      <span class="source__value">数据待更新</span>
    </p>

    <!-- 口径说明由后端下发，原样展示，不改写 -->
    <p v-if="source && source.notes" class="source__notes">{{ source.notes }}</p>
  </section>
</template>

<script setup>
/**
 * 数据看板 · 数据来源信息条
 * -------------------------------------------------
 * 只展示接口返回的 market_meta（经 api/market.js 归一化）。
 * - 主行固定展示「样本来源：…（样本量，截至日期）」；
 * - 副行提示样本公司范围与结构代表性；
 * - 薪资缺失时明确写「来源未公开」，不留空、不估算。
 * 没有 market_meta 时显示「数据来源待更新」，不编造口径。
 */
defineProps({
  source: { type: Object, default: null },
})
</script>

<style scoped>
.source {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: var(--space-2) var(--space-4);
  font-size: 12px;
  line-height: 18px;
}

.source__headline {
  font-size: 13px;
  line-height: 20px;
  font-weight: 600;
  color: var(--color-label);
}

.source__caveat,
.source__note,
.source__notes,
.source__salary {
  color: var(--color-label-secondary);
  overflow-wrap: anywhere;
}

.source__empty {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.source__label {
  flex-shrink: 0;
  color: var(--color-label-tertiary);
}

.source__value {
  color: var(--color-label-secondary);
}
</style>
