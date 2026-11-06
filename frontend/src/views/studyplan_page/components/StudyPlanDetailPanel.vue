<template>
  <section class="plan-detail surface-card">
    <div v-if="loading" class="plan-detail__state"><el-skeleton :rows="3" animated /></div>

    <div v-else-if="error" class="plan-detail__state">
      <p class="plan-detail__error">{{ error }}</p>
      <el-button size="small" @click="load">重试</el-button>
    </div>

    <template v-else-if="detail">
      <header class="plan-detail__head">
        <div>
          <p class="plan-detail__title">{{ detail.title }}</p>
          <p class="plan-detail__meta">{{ [detail.goal, detail.status, detail.updatedAt && `更新 ${detail.updatedAt}`].filter(Boolean).join(' · ') }}</p>
        </div>
        <span class="plan-detail__progress-text">{{ detail.progress }}%</span>
      </header>

      <el-progress :percentage="detail.progress" :stroke-width="6" :show-text="false" />

      <!-- 真实接口返回周任务；mock 样本只有 outline/practice -->
      <ul v-if="detail.tasks.length" class="plan-detail__tasks">
        <li v-for="task in detail.tasks" :key="task.id" class="plan-detail__task">
          <div class="plan-detail__task-main">
            <p class="plan-detail__task-title">
              <span class="plan-detail__week">第 {{ task.weekIndex }} 周</span>
              {{ task.title }}
            </p>
            <p v-if="task.description" class="plan-detail__task-desc">{{ task.description }}</p>
            <p class="plan-detail__task-meta">
              {{ [task.skillName, task.priority && `优先级${task.priority}`, task.hours && `约 ${task.hours} 小时`].filter(Boolean).join(' · ') }}
            </p>
          </div>
          <el-select
            :model-value="task.rawStatus"
            size="small"
            class="plan-detail__task-status"
            :disabled="updatingId === task.id"
            @update:model-value="(value) => changeStatus(task, value)"
          >
            <el-option v-for="(label, value) in TASK_STATUS" :key="value" :label="label" :value="value" />
          </el-select>
        </li>
      </ul>

      <template v-else>
        <div v-if="detail.outline.length" class="plan-detail__outline">
          <p v-for="line in detail.outline" :key="line" class="plan-detail__outline-line">{{ line }}</p>
        </div>
        <div v-if="detail.practice" class="plan-detail__practice">
          <p class="plan-detail__practice-title">{{ detail.practice.title }}</p>
          <p class="plan-detail__task-meta">预计时长：{{ detail.practice.duration }}</p>
          <ul class="plan-detail__steps">
            <li v-for="step in detail.practice.steps" :key="step">{{ step }}</li>
          </ul>
        </div>
        <p v-if="!detail.outline.length && !detail.practice" class="plan-detail__task-meta">
          该计划没有任务数据。
        </p>
      </template>

      <section class="plan-detail__recommend">
        <div class="plan-detail__recommend-head">
          <p class="plan-detail__recommend-title">推荐资源</p>
          <span class="plan-detail__recommend-note">按计划目标匹配</span>
        </div>

        <div v-if="recommendLoading" class="plan-detail__state">
          <el-skeleton :rows="2" animated />
        </div>

        <div v-else-if="recommendError" class="plan-detail__recommend-state">
          <p class="plan-detail__error">{{ recommendError }}</p>
          <el-button size="small" @click="loadRecommendations">重试</el-button>
        </div>

        <p v-else-if="!recommendations.length" class="plan-detail__recommend-empty">
          该计划暂无匹配资源。可到学习资源区浏览，或从链接导入外部资料。
        </p>

        <ul v-else class="plan-detail__recommend-list">
          <li
            v-for="item in recommendations"
            :key="item.id"
            class="plan-detail__recommend-item"
          >
            <div class="plan-detail__recommend-row">
              <p class="plan-detail__recommend-name">{{ item.title }}</p>
              <span class="plan-detail__recommend-category">{{ item.category }}</span>
            </div>
            <p class="plan-detail__task-meta">
              {{ [item.levelLabel, item.durationMinutes && `约 ${item.durationMinutes} 分钟`].filter(Boolean).join(' · ') }}
            </p>
            <p v-if="item.matchReason" class="plan-detail__recommend-reason">
              {{ item.matchReason }}
            </p>
          </li>
        </ul>
      </section>

      <p class="plan-detail__hint">
        任务由后端按技能差距生成；状态更新会立即写入 PATCH /study-plans/{planId}/tasks/{taskId}。
      </p>
    </template>
  </section>
</template>

<script setup>
/**
 * 学习计划 · 原地详情
 * -------------------------------------------------
 * 真实模式：GET /api/v1/study-plans/{id} 取周任务，PATCH 更新状态；
 * mock 模式：GET /study-plan/{id} 只有 outline/practice，不伪造任务。
 */
import { ref, watch } from 'vue'

import { getPlanRecommendations } from '@/api/learningResources'
import { TASK_STATUS, describeStudyError, getStudyPlanDetail, updateStudyTask } from '@/api/studyPlans'

const props = defineProps({
  planId: { type: String, required: true },
})

const emit = defineEmits(['updated'])

const detail = ref(null)
const loading = ref(false)
const error = ref('')
const updatingId = ref('')

const recommendations = ref([])
const recommendLoading = ref(false)
const recommendError = ref('')

async function load() {
  if (!props.planId) return
  loading.value = true
  error.value = ''
  try {
    detail.value = await getStudyPlanDetail(props.planId)
  } catch (e) {
    error.value = describeStudyError(e)
  } finally {
    loading.value = false
  }
}

async function loadRecommendations() {
  if (!props.planId) return
  recommendLoading.value = true
  recommendError.value = ''
  try {
    const result = await getPlanRecommendations(props.planId)
    recommendations.value = result.items
  } catch (e) {
    recommendations.value = []
    recommendError.value = e?.message || '推荐资源加载失败，请稍后重试'
  } finally {
    recommendLoading.value = false
  }
}

async function changeStatus(task, value) {
  if (value === task.rawStatus) return
  updatingId.value = task.id
  error.value = ''
  try {
    await updateStudyTask(props.planId, task.id, value)
    ElMessage.success(`任务已标记为「${TASK_STATUS[value]}」`)
    await load()
    emit('updated')
  } catch (e) {
    error.value = describeStudyError(e)
  } finally {
    updatingId.value = ''
  }
}

watch(
  () => props.planId,
  () => {
    load()
    loadRecommendations()
  },
  { immediate: true },
)
</script>

<style scoped>
.plan-detail {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  padding: var(--space-4);
}

.plan-detail__state {
  padding: var(--space-2) 0;
}

.plan-detail__error {
  font-size: 13px;
  color: var(--color-danger);
}

.plan-detail__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.plan-detail__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.plan-detail__meta {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.plan-detail__progress-text {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-accent);
}

.plan-detail__tasks,
.plan-detail__steps {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.plan-detail__task {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.plan-detail__task-main {
  flex: 1;
  min-width: 0;
}

.plan-detail__task-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.plan-detail__week {
  margin-right: var(--space-1);
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 500;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.plan-detail__task-desc {
  margin-top: 2px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.plan-detail__task-meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.plan-detail__task-status {
  flex-shrink: 0;
  width: 104px;
}

.plan-detail__outline {
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.plan-detail__outline-line {
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.plan-detail__practice {
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.plan-detail__practice-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.plan-detail__steps {
  margin-top: var(--space-2);
  padding-left: var(--space-4);
  list-style: disc;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.plan-detail__recommend {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding-top: var(--space-3);
  border-top: 1px solid var(--color-separator);
}

.plan-detail__recommend-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
}

.plan-detail__recommend-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.plan-detail__recommend-note {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.plan-detail__recommend-state {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.plan-detail__recommend-empty {
  padding: var(--space-3);
  border-radius: var(--radius-control);
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.plan-detail__recommend-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.plan-detail__recommend-item {
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.plan-detail__recommend-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-2);
}

.plan-detail__recommend-name {
  font-size: 13px;
  font-weight: 600;
  line-height: 20px;
  color: var(--color-label);
}

.plan-detail__recommend-category {
  flex-shrink: 0;
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.plan-detail__recommend-reason {
  margin-top: 2px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-accent);
}

.plan-detail__hint {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .plan-detail__task {
    flex-direction: column;
  }

  .plan-detail__task-status {
    width: 100%;
  }
}
</style>
