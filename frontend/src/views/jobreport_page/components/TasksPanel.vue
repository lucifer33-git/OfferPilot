<template>
  <section class="tasks">
    <ReportListPanel @open-report="$emit('open-report', $event)" />
    <TaskQueuePanel />
  </section>
</template>

<script setup>
/**
 * 求职报告 · 任务面板
 * -------------------------------------------------
 * 组合两个独立面板：匹配报告列表（分页）与生成任务状态。
 * 拆分后单文件保持在 300 行以内，也便于后续替换为真实接口。
 */
import ReportListPanel from './ReportListPanel.vue'
import TaskQueuePanel from './TaskQueuePanel.vue'

defineEmits(['open-report'])
</script>

<style scoped>
.tasks {
  display: flex;
  flex-direction: column;
  gap: var(--space-7);
}
</style>
