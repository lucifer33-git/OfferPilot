<template>
  <div class="empty-state">
    <span class="empty-state__icon">
      <component :is="icon" :size="22" />
    </span>
    <p class="empty-state__title">{{ title }}</p>
    <p v-if="description" class="empty-state__description">{{ description }}</p>
    <div v-if="$slots.action" class="empty-state__action">
      <slot name="action" />
    </div>
  </div>
</template>

<script setup>
/**
 * 空状态占位（规划文档 §5.5「Empty / Skeleton」）
 * -------------------------------------------------
 * 不使用 Element 默认大插画：圆形浅色底 + 线性图标 + 一句说明；
 * 可选插槽放一个主操作（如"新建计划"）。
 */
import { Inbox } from 'lucide-vue-next'

defineProps({
  title: { type: String, required: true },
  description: { type: String, default: '' },
  // 传入 lucide 图标组件；默认收件箱
  icon: { type: [Object, Function], default: () => Inbox },
})
</script>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: var(--space-7) var(--space-4);
  text-align: center;
}

.empty-state__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  margin-bottom: var(--space-3);
  border-radius: 50%;
  color: var(--color-label-tertiary);
  background-color: var(--color-fill-secondary);
}

.empty-state__title {
  font-size: 15px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.empty-state__description {
  margin-top: var(--space-1);
  max-width: 360px;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.empty-state__action {
  margin-top: var(--space-4);
}

@media (max-width: 767px) {
  .empty-state {
    padding: var(--space-6) var(--space-2);
  }
}
</style>
