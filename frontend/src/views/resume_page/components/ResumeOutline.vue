<template>
  <aside class="surface-card outline">
    <SectionHeader title="资料大纲" description="分区导航与缺项提示。" />

    <!-- 完整度来自 mock 简历数据 -->
    <div class="outline__completeness">
      <span>资料完整度</span>
      <span class="outline__completeness-value">{{ resume.completeness }}%</span>
    </div>

    <ul class="outline__list">
      <li
        v-for="section in resume.sections"
        :key="section.key"
        class="outline__item"
        :title="section.summary"
      >
        <Circle :size="8" class="outline__dot" />
        <span class="outline__item-title">{{ section.title }}</span>
        <span class="outline__item-percent">{{ section.completeness }}%</span>
      </li>
    </ul>

    <!-- TODO(resume): 点击分区滚动到表单对应区块的能力待接入 -->
    <p class="outline__hint">点击定位表单区块（待接入）</p>
  </aside>
</template>

<script setup>
/**
 * 简历排版 · 左侧大纲（§9.5）
 * -------------------------------------------------
 * 资料分组与完整度来自 mock 简历对象，由父页面传入。
 */
import { Circle } from 'lucide-vue-next'

import SectionHeader from '@/components/common/SectionHeader.vue'

defineProps({
  resume: { type: Object, required: true },
})
</script>

<style scoped>
.outline {
  display: flex;
  flex-direction: column;
  padding: var(--space-3);
}

.outline__completeness {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-2) 0 var(--space-3);
  font-size: 13px;
  color: var(--color-label-secondary);
}

.outline__completeness-value {
  color: var(--color-accent);
  font-weight: 600;
}

.outline__list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.outline__item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  height: 36px;
  padding: 0 var(--space-2);
  border-radius: var(--radius-sm);
  font-size: 14px;
  color: var(--color-label-secondary);
}

.outline__item:hover {
  background-color: var(--color-fill-secondary);
}

.outline__dot {
  color: var(--color-label-quaternary);
}

.outline__item-title {
  flex: 1;
}

.outline__item-percent {
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.outline__hint {
  margin-top: var(--space-3);
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}
</style>
