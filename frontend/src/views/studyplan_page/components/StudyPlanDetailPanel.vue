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
          <p class="plan-detail__title">
            <span>{{ detail.title }}</span>
            <TemplateBadge v-if="detail.template?.isTemplate" />
          </p>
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

        <div v-else-if="!recommendations.length" class="plan-detail__recommend-empty">
          <p class="plan-detail__recommend-empty-title">这个方向的资料正在补充</p>
          <p v-if="requestRecord" class="plan-detail__recommend-empty-desc">
            已收到「{{ requestRecord.targetTitle }}」的资料需求{{
              requestRecord.id ? `（编号 ${requestRecord.id}）` : ''
            }}，我们会优先补充这个方向。
          </p>
          <p v-else class="plan-detail__recommend-empty-desc">
            当前岗位方向还没有匹配到站内资源。告诉我们你想要什么内容，我们会优先补充。
          </p>
          <el-button v-if="!requestRecord" size="small" @click="openRequestDialog">
            告诉我们要什么方向
          </el-button>
        </div>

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
            <span v-if="item.matchedSkills?.length" class="plan-detail__recommend-skills">
              <span class="plan-detail__recommend-skills-label">命中技能</span>
              <span
                v-for="skill in item.matchedSkills"
                :key="skill"
                class="plan-detail__recommend-skill"
              >
                {{ skill }}
              </span>
            </span>
            <p v-else-if="item.matchReason" class="plan-detail__recommend-reason">
              {{ item.matchReason }}
            </p>
          </li>
        </ul>
      </section>

      <p class="plan-detail__hint">
        任务由后端按技能差距生成，状态更新会立即保存。
      </p>

      <el-dialog
        v-model="requestDialogVisible"
        title="告诉我们要什么方向"
        width="460px"
        append-to-body
      >
        <el-form label-position="top" @submit.prevent>
          <el-form-item label="目标岗位" required>
            <el-input
              v-model="requestForm.targetTitle"
              placeholder="如：前端开发工程师"
              :maxlength="64"
              show-word-limit
            />
          </el-form-item>
          <el-form-item label="补充说明（选填）">
            <el-input
              v-model="requestForm.note"
              type="textarea"
              :rows="3"
              :maxlength="200"
              show-word-limit
              placeholder="例如：想看前端工程化实战项目、校招面试题或学习路线"
            />
          </el-form-item>
        </el-form>

        <p v-if="requestError" class="plan-detail__error" role="alert">{{ requestError }}</p>
        <p class="plan-detail__request-hint">
          目标岗位已自动带出，可以修改；提交不会消耗生成额度。
        </p>

        <template #footer>
          <el-button @click="requestDialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="requestSubmitting" @click="submitRequest">
            提交需求
          </el-button>
        </template>
      </el-dialog>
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
import { reactive, ref, watch } from 'vue'

import TemplateBadge from '@/components/common/TemplateBadge.vue'
import { getPlanRecommendations } from '@/api/learningResources'
import { describeResourceFeedbackError, submitResourceRequest } from '@/api/resourceFeedback'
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

/* 资料需求反馈：按计划记录已提交状态，避免重复提交 */
const REQUEST_STORAGE_PREFIX = 'offerpilot_resource_request:'
const requestDialogVisible = ref(false)
const requestSubmitting = ref(false)
const requestError = ref('')
const requestRecord = ref(null)
const requestForm = reactive({ targetTitle: '', note: '' })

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

function requestStorageKey() {
  return `${REQUEST_STORAGE_PREFIX}${props.planId}`
}

function readRequestRecord() {
  try {
    const raw = localStorage.getItem(requestStorageKey())
    if (!raw) return null
    const parsed = JSON.parse(raw)
    return parsed && parsed.targetTitle ? parsed : null
  } catch {
    return null
  }
}

function saveRequestRecord(record) {
  requestRecord.value = record
  try {
    localStorage.setItem(requestStorageKey(), JSON.stringify(record))
  } catch {
    // 隐私模式或存储配额不足时只保留当前会话状态
  }
}

function openRequestDialog() {
  requestError.value = ''
  requestForm.note = ''
  // 岗位词自动带出，用户仍可修改
  requestForm.targetTitle = requestRecord.value?.targetTitle || detail.value?.targetTitle || ''
  requestDialogVisible.value = true
}

async function submitRequest() {
  if (requestSubmitting.value || requestRecord.value) return
  const targetTitle = requestForm.targetTitle.trim()
  if (!targetTitle) {
    requestError.value = '请填写目标岗位方向'
    return
  }

  requestSubmitting.value = true
  requestError.value = ''
  try {
    const result = await submitResourceRequest({
      targetTitle,
      note: requestForm.note,
      planId: props.planId,
    })
    saveRequestRecord({
      id: result.id,
      targetTitle,
      status: result.status,
      createdAt: new Date().toISOString(),
    })
    requestDialogVisible.value = false
    ElMessage.success(`已收到「${targetTitle}」的资料需求，我们会优先补充`)
  } catch (e) {
    requestError.value = describeResourceFeedbackError(e)
  } finally {
    requestSubmitting.value = false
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
    requestRecord.value = readRequestRecord()
    requestDialogVisible.value = false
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
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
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
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.plan-detail__recommend-empty-title {
  margin: 0;
  font-size: 13px;
  line-height: 20px;
  font-weight: 600;
  color: var(--color-label);
}

.plan-detail__recommend-empty-desc {
  margin: 0;
  font-size: 12px;
  line-height: 19px;
  color: var(--color-label-secondary);
}

.plan-detail__recommend-skills {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  margin-top: 4px;
}

.plan-detail__recommend-skills-label {
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.plan-detail__recommend-skill {
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 17px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.plan-detail__request-hint {
  margin: var(--space-2) 0 0;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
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
