<template>
  <header class="page-title">
    <div class="page-title__text">
      <p v-if="eyebrow" class="page-title__eyebrow">{{ eyebrow }}</p>
      <h1 class="text-title-1 page-title__heading">{{ title }}</h1>
      <p v-if="description" class="page-title__description">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="page-title__actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup>
/**
 * 页面主标题（规划文档 §4.2「页面主标题」）
 * -------------------------------------------------
 * Title 1 级别大标题 + 8px 间距下的描述；右侧可放页面级操作。
 * 只做排版，不承载任何数据逻辑。
 */
defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
  // 标题上方的小字标签（可选，用于模块归属提示）
  eyebrow: { type: String, default: '' },
})
</script>

<style scoped>
.page-title {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-3);
  flex-wrap: wrap;
}

.page-title__eyebrow {
  margin-bottom: var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.page-title__heading {
  color: var(--color-label);
}

.page-title__description {
  margin-top: var(--space-2);
  max-width: 640px;
  font-size: 15px;
  line-height: 22px;
  color: var(--color-label-secondary);
}

.page-title__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  flex-wrap: wrap;
}

@media (max-width: 767px) {
  .page-title__actions {
    width: 100%;
  }
}
</style>
