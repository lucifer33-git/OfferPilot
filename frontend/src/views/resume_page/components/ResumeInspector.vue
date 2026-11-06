<template>
  <aside class="surface-card resume-inspector">
    <SectionHeader title="目标岗位" description="来自简历样本数据。" />
    <p class="resume-inspector__value">{{ resume.targetRole }}</p>

    <SectionHeader title="模板设置" description="模板、字体与页数限制。" />
    <div class="resume-inspector__template">
      <span class="resume-inspector__swatch" />
      <span class="resume-inspector__value">{{ resume.template }}</span>
    </div>
    <p class="resume-inspector__placeholder">更新时间：{{ resume.updatedAt }}</p>

    <SectionHeader title="校对清单" description="问题项可点击定位（待接入）。" />
    <ul class="resume-inspector__checklist">
      <li v-for="item in resume.checks" :key="item.label" class="resume-inspector__check">
        <CheckCircle2 v-if="item.status === '通过'" :size="14" class="resume-inspector__check-icon is-pass" />
        <AlertCircle v-else :size="14" class="resume-inspector__check-icon is-warn" />
        <span>{{ item.label }}</span>
        <span class="resume-inspector__check-status">{{ item.status }}</span>
      </li>
    </ul>
  </aside>
</template>

<script setup>
/**
 * 简历排版 · 右侧检查器（§9.5）
 * -------------------------------------------------
 * 目标岗位、模板设置与校对清单均来自父页面传入的 mock 简历对象。
 */
import { AlertCircle, CheckCircle2 } from 'lucide-vue-next'

import SectionHeader from '@/components/common/SectionHeader.vue'

defineProps({
  resume: { type: Object, required: true },
})
</script>

<style scoped>
.resume-inspector {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3);
}

.resume-inspector :deep(.section-header) {
  margin-bottom: var(--space-1);
}

.resume-inspector__placeholder {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.resume-inspector__value {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.resume-inspector__template {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.resume-inspector__swatch {
  width: 32px;
  height: 40px;
  border-radius: 4px;
  background-color: var(--color-surface);
  box-shadow: var(--shadow-1);
}

.resume-inspector__checklist {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.resume-inspector__check {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: 13px;
  color: var(--color-label-secondary);
}

.resume-inspector__check-icon.is-pass {
  color: var(--color-success, #1f8a4c);
}

.resume-inspector__check-icon.is-warn {
  color: var(--color-warning, #b26a00);
}

.resume-inspector__check-status {
  margin-left: auto;
  font-size: 11px;
  color: var(--color-label-tertiary);
}
</style>
