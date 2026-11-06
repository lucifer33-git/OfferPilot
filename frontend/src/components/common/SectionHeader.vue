<template>
  <div class="section-header">
    <div class="section-header__text">
      <h2 class="text-title-3 section-header__title">{{ title }}</h2>
      <p v-if="description" class="section-header__description">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="section-header__actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<script setup>
/**
 * 区块标题（规划文档 §7.1 通用 UI）
 * -------------------------------------------------
 * 用于页面内部的功能区块；标题 3 级别 + 13px 次要说明，右侧可放区块级操作。
 */
defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
})
</script>

<style scoped>
.section-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-3);
  flex-wrap: wrap;
  margin-bottom: var(--space-3);
}

.section-header__title {
  color: var(--color-label);
}

.section-header__description {
  margin-top: var(--space-1);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-secondary);
}

.section-header__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}
</style>
