<template>
  <div class="page page--editorial feedback-admin">
    <PageTitle
      eyebrow="Admin · 反馈管理"
      title="反馈管理"
      description="处理状态并跟进用户反馈。学校管理员只能看到本校反馈，范围由后端按角色校验。"
    />

    <section class="surface-card feedback-admin__panel">
      <div class="feedback-admin__toolbar">
        <div class="feedback-admin__scope">
          <span class="feedback-admin__scope-label">数据范围</span>
          <span class="feedback-admin__scope-value">{{ scopeText }}</span>
        </div>
        <div class="feedback-admin__filters">
          <el-select v-model="statusFilter" placeholder="全部状态" clearable class="feedback-admin__select" @change="load(1)">
            <el-option
              v-for="item in FEEDBACK_STATUS_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-button text :loading="loading" @click="load(1)">刷新</el-button>
        </div>
      </div>

      <p v-if="errorMessage" class="feedback-admin__error" role="alert">{{ errorMessage }}</p>

      <div v-else-if="!items.length && !loading" class="feedback-admin__empty">
        <p class="feedback-admin__empty-title">暂无反馈</p>
        <p class="feedback-admin__empty-desc">切换状态筛选或稍后再试。</p>
      </div>

      <ul v-else class="feedback-admin__items">
        <li v-for="item in items" :key="item.id" class="feedback-admin__item">
          <div class="feedback-admin__item-head">
            <span class="feedback-admin__type">{{ item.typeLabel }}</span>
            <span class="feedback-admin__status" :class="`feedback-admin__status--${item.status.toLowerCase()}`">
              {{ item.statusLabel }}
            </span>
            <span v-if="item.schoolName" class="feedback-admin__school">{{ item.schoolName }}</span>
            <span v-if="item.createdAt" class="feedback-admin__time">{{ formatTime(item.createdAt) }}</span>
          </div>

          <p class="feedback-admin__content">{{ item.content }}</p>

          <div class="feedback-admin__meta">
            <span v-if="item.pagePath">来源页面：{{ item.pagePath }}</span>
            <span v-if="item.contact">联系方式：{{ item.contact }}</span>
          </div>

          <p v-if="item.handlerNote" class="feedback-admin__note">处理说明：{{ item.handlerNote }}</p>

          <div class="feedback-admin__actions">
            <el-select
              v-model="draftStatus[item.id]"
              size="small"
              class="feedback-admin__status-select"
            >
              <el-option
                v-for="option in FEEDBACK_STATUS_OPTIONS"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
            <el-button
              size="small"
              round
              type="primary"
              :loading="savingId === item.id"
              :disabled="draftStatus[item.id] === item.status"
              @click="handleUpdate(item)"
            >
              更新状态
            </el-button>
          </div>
        </li>
      </ul>

      <div v-if="items.length < total" class="feedback-admin__more">
        <el-button round :loading="loading" @click="load(page + 1)">加载更多</el-button>
      </div>
    </section>
  </div>
</template>

<script setup>
/**
 * 反馈管理（/admin/feedback，SCHOOL_ADMIN 及以上）
 * -------------------------------------------------
 * - 只做状态筛选与处理；学校范围由后端按角色收敛，前端不传 school 参数、不自行扩大；
 * - 角色判断统一走 useAdminAccess（三档模型）。
 */
import { computed, onMounted, reactive, ref } from 'vue'

import {
  FEEDBACK_STATUS_OPTIONS,
  describeFeedbackError,
  listFeedback,
  updateFeedbackStatus,
} from '@/api/feedback'
import { useAdminAccess } from '@/composables/useAdminAccess'

const { isSuperAdmin, checkAdminAccess } = useAdminAccess()

const scopeText = computed(() =>
  isSuperAdmin.value ? '全部学校（超级管理员）' : '仅本校（学校管理员）',
)

const statusFilter = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const loading = ref(false)
const errorMessage = ref('')
const savingId = ref('')
const draftStatus = reactive({})

async function load(targetPage = 1) {
  if (loading.value) return
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await listFeedback({
      status: statusFilter.value,
      page: targetPage,
      pageSize,
    })
    items.value = targetPage === 1 ? result.items : [...items.value, ...result.items]
    total.value = result.total
    page.value = result.page
    result.items.forEach((item) => {
      draftStatus[item.id] = item.status
    })
  } catch (error) {
    errorMessage.value = describeFeedbackError(error)
  } finally {
    loading.value = false
  }
}

async function handleUpdate(item) {
  const nextStatus = draftStatus[item.id]
  if (!nextStatus || nextStatus === item.status || savingId.value) return
  savingId.value = item.id
  errorMessage.value = ''
  try {
    const updated = await updateFeedbackStatus(item.id, nextStatus)
    if (updated) {
      Object.assign(item, updated)
      draftStatus[item.id] = item.status
    }
    ElMessage.success('状态已更新')
  } catch (error) {
    errorMessage.value = describeFeedbackError(error)
  } finally {
    savingId.value = ''
  }
}

function formatTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

onMounted(async () => {
  await checkAdminAccess()
  load(1)
})
</script>

<style scoped>
.feedback-admin__panel {
  padding: var(--space-4);
}

.feedback-admin__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-3);
}

.feedback-admin__scope {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
  font-size: 13px;
  color: var(--color-label-secondary);
}

.feedback-admin__scope-label {
  color: var(--color-label-tertiary);
}

.feedback-admin__filters {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.feedback-admin__select {
  width: 160px;
}

.feedback-admin__error {
  margin: var(--space-2) 0;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.feedback-admin__empty {
  padding: var(--space-4) 0;
  text-align: center;
}

.feedback-admin__empty-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.feedback-admin__empty-desc {
  margin-top: 4px;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.feedback-admin__items {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.feedback-admin__item {
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.feedback-admin__item-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.feedback-admin__type {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.feedback-admin__status {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 17px;
  color: var(--color-label-secondary);
  background-color: var(--color-material);
}

.feedback-admin__status--new {
  color: var(--color-accent);
}

.feedback-admin__status--resolved {
  color: var(--color-success, #34c759);
}

.feedback-admin__school,
.feedback-admin__time {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.feedback-admin__time {
  margin-left: auto;
}

.feedback-admin__content {
  margin-top: var(--space-2);
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label);
  white-space: pre-wrap;
  word-break: break-word;
}

.feedback-admin__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-top: 6px;
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.feedback-admin__note {
  margin-top: 4px;
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-secondary);
}

.feedback-admin__actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.feedback-admin__status-select {
  width: 120px;
}

.feedback-admin__more {
  display: flex;
  justify-content: center;
  margin-top: var(--space-3);
}
</style>
