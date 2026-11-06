<template>
  <div class="task-queue">
    <SectionHeader
      title="生成任务"
      description="最近 10 份报告的生成状态；接口只返回状态，时间与分数以列表为准。"
    />

    <div v-if="loading" class="surface-card task-queue__state">
      <el-skeleton :rows="3" animated />
    </div>

    <div v-else-if="error" class="surface-card task-queue__state">
      <el-result icon="warning" title="任务加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="loadTasks">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!tasks.length" class="surface-card task-queue__state">
      <EmptyState
        title="暂无生成任务"
        description="当前为空态场景，生成任务会显示在这里。"
        :icon="ClipboardList"
      />
    </div>

    <ul v-else class="surface-card task-queue__list">
      <li v-for="task in tasks" :key="task.id" class="task-queue__item">
        <span class="task-queue__name">{{ task.name }}</span>
        <span class="task-queue__time">{{ task.createdAt }}</span>
        <span class="task-queue__status" :class="statusClass(task.status)">{{ task.status }}</span>
        <span v-if="task.progress !== null && task.progress !== undefined" class="task-queue__progress">
          {{ task.progress }}%
        </span>
      </li>
    </ul>
  </div>
</template>

<script setup>
/**
 * 求职报告 · 生成任务队列（mock 状态）
 */
import { computed, onMounted } from 'vue'
import { ClipboardList } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getReportTasks } from '@/api/reports'
import { useAsyncData } from '@/composables/useAsyncData'

const { data, loading, error, load } = useAsyncData(getReportTasks, null)
const tasks = computed(() => data.value?.list || [])

function loadTasks() {
  load({ page: 1, pageSize: 10 })
}

/** 任务状态到样式类：避免把中文直接写进 CSS 选择器 */
function statusClass(status) {
  if (status === '已完成') return 'is-done'
  if (status === '生成中' || status === '排队中') return 'is-running'
  return 'is-failed'
}

onMounted(loadTasks)
</script>

<style scoped>
.task-queue {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.task-queue__state {
  padding: var(--space-3);
}

.task-queue__list {
  margin: 0;
  padding: var(--space-2) var(--space-3);
  list-style: none;
}

.task-queue__item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 10px 0;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.task-queue__item + .task-queue__item {
  margin-top: 2px;
}

.task-queue__name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--color-label);
}

.task-queue__time {
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.task-queue__status {
  flex-shrink: 0;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  background-color: var(--color-fill-secondary);
}

.task-queue__status.is-done {
  color: var(--color-success, #1f8a4c);
}

.task-queue__status.is-running {
  color: var(--color-accent);
}

.task-queue__status.is-failed {
  color: var(--color-danger, #c0392b);
}

.task-queue__progress {
  width: 40px;
  text-align: right;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .task-queue__time {
    display: none;
  }
}
</style>
