<template>
  <!-- 唯一允许 v-html 的位置：内容由 renderMarkdown 转义并生成 -->
  <div class="markdown-view" v-html="html" />
</template>

<script setup>
import { computed } from 'vue'

import { renderMarkdown } from '../../utils/markdown'

const props = defineProps({
  source: { type: String, default: '' },
})

const html = computed(() => renderMarkdown(props.source))
</script>

<style scoped>
.markdown-view {
  font-size: 14px;
  line-height: 24px;
  color: var(--color-label);
  word-break: break-word;
}

.markdown-view :deep(h1),
.markdown-view :deep(h2),
.markdown-view :deep(h3),
.markdown-view :deep(h4) {
  margin: var(--space-4) 0 var(--space-2);
  font-weight: 600;
  line-height: 1.35;
  color: var(--color-label);
}

.markdown-view :deep(h1) {
  font-size: 22px;
}

.markdown-view :deep(h2) {
  font-size: 18px;
}

.markdown-view :deep(h3),
.markdown-view :deep(h4) {
  font-size: 16px;
}

.markdown-view :deep(p) {
  margin: var(--space-2) 0;
  color: var(--color-label-secondary);
}

.markdown-view :deep(ul),
.markdown-view :deep(ol) {
  margin: var(--space-2) 0;
  padding-left: 22px;
  color: var(--color-label-secondary);
}

.markdown-view :deep(li) {
  margin: 4px 0;
}

.markdown-view :deep(code) {
  padding: 1px 5px;
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  font-size: 13px;
  color: var(--color-label);
}

.markdown-view :deep(.md-code) {
  margin: var(--space-3) 0;
  padding: var(--space-3);
  overflow-x: auto;
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-md);
  background-color: var(--color-fill-secondary);
}

.markdown-view :deep(.md-code code) {
  padding: 0;
  background: transparent;
  font-size: 13px;
  line-height: 1.6;
}

.markdown-view :deep(blockquote) {
  margin: var(--space-3) 0;
  padding: var(--space-2) var(--space-3);
  border-left: 3px solid var(--color-accent);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  background-color: var(--color-fill-secondary);
  color: var(--color-label-secondary);
}

.markdown-view :deep(table) {
  width: 100%;
  margin: var(--space-3) 0;
  border-collapse: collapse;
  font-size: 13px;
}

.markdown-view :deep(th),
.markdown-view :deep(td) {
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-separator);
  text-align: left;
  color: var(--color-label-secondary);
}

.markdown-view :deep(th) {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
  font-weight: 600;
}

.markdown-view :deep(a) {
  color: var(--color-accent);
  text-decoration: none;
  word-break: break-all;
}

.markdown-view :deep(a:hover) {
  text-decoration: underline;
}

.markdown-view :deep(hr) {
  margin: var(--space-4) 0;
  border: 0;
  border-top: 1px solid var(--color-separator);
}

.markdown-view :deep(strong) {
  color: var(--color-label);
  font-weight: 600;
}
</style>
