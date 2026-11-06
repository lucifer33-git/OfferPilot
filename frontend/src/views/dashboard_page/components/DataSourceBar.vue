<template>
  <!-- 数据来源信息条：统计口径透明化，字段缺失时不做推测 -->
  <section class="surface-card source" aria-label="数据来源">
    <p class="source__line">
      <span class="source__label">数据来源</span>
      <span v-if="source && source.available" class="source__value">{{ source.description }}</span>
      <span v-else class="source__value">数据待更新</span>
      <!-- 企业覆盖范围说明：与来源同一行的内联小字，弱化字色，不单独占区块 -->
      <span v-if="source && source.caveat" class="source__inline">{{ source.caveat }}</span>
    </p>

    <!-- source_note 也来自接口；未返回时不占位 -->
    <p v-if="source && source.sourceNote" class="source__note">{{ source.sourceNote }}</p>

    <!-- 薪资口径全页只说明一次；后端返回真实薪资后会自动消失 -->
    <p v-if="!salaryCollected" class="source__salary">薪资字段未采集，本页不含薪资统计。</p>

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
 * - 企业覆盖范围说明作为同一行的内联小字，不单独占区块；
 * - 薪资未采集时只在口径区说明一次，不再逐条渲染「来源未公开」；
 * 没有 market_meta 时显示「数据来源待更新」，不编造口径。
 */
defineProps({
  source: { type: Object, default: null },
  // 指标卡是否已有可展示的平均薪资；有则不显示未采集说明
  salaryCollected: { type: Boolean, default: false },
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

.source__line {
  overflow-wrap: anywhere;
}

.source__label {
  margin-right: 6px;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.source__value {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

/* 企业范围说明弱化一档：11px + 三级字色，随来源行自然换行 */
.source__inline {
  margin-left: 6px;
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.source__note,
.source__notes,
.source__salary {
  font-size: 11px;
  color: var(--color-label-tertiary);
  overflow-wrap: anywhere;
}
</style>
