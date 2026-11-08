<template>
  <div class="page page--editorial moderation-admin">
    <PageTitle
      eyebrow="Admin · 内容审核"
      title="内容审核"
      description="复核社区帖子与评论。学校管理员仅限本校，超级管理员可查看全部并筛选学校。"
    />

    <section class="surface-card moderation-admin__panel">
      <div class="moderation-admin__toolbar">
        <div class="moderation-admin__scope">
          <span class="moderation-admin__scope-label">数据范围</span>
          <span class="moderation-admin__scope-value">{{ scopeText }}</span>
        </div>

        <div class="moderation-admin__filters">
          <el-segmented
            v-model="contentType"
            :options="CONTENT_TYPE_OPTIONS"
            class="moderation-admin__segmented"
            @change="load(1)"
          />
          <el-select
            v-model="statusFilter"
            class="moderation-admin__select"
            placeholder="筛选状态"
            @change="load(1)"
          >
            <el-option
              v-for="item in MODERATION_STATUS_FILTERS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-select
            v-if="isSuperAdmin"
            v-model="schoolFilter"
            class="moderation-admin__select"
            placeholder="全部学校"
            clearable
            @change="load(1)"
          >
            <el-option
              v-for="item in SCHOOL_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-button text :loading="loading" @click="load(1)">刷新</el-button>
        </div>
      </div>

      <p v-if="errorMessage" class="moderation-admin__error" role="alert">{{ errorMessage }}</p>
      <p v-if="actionError" class="moderation-admin__error" role="alert">{{ actionError }}</p>

      <p v-if="loading && !items.length" class="moderation-admin__loading">正在加载审核队列…</p>

      <div v-else-if="!items.length" class="moderation-admin__empty">
        <p class="moderation-admin__empty-title">当前筛选下没有内容</p>
        <p class="moderation-admin__empty-desc">切换状态、学校筛选或稍后再试。</p>
      </div>

      <ul v-else class="moderation-admin__items">
        <li v-for="item in items" :key="`${item.contentType}-${item.id}`" class="moderation-admin__item">
          <div class="moderation-admin__item-head">
            <span class="moderation-admin__type">{{ item.contentType === 'POST' ? '帖子' : '评论' }}</span>
            <span class="moderation-admin__status" :class="statusClass(item)">
              {{ describeStatusLabel(item) }}
            </span>
            <span v-if="item.author.schoolName" class="moderation-admin__school">
              {{ item.author.schoolName }}
            </span>
            <span class="moderation-admin__time">{{ formatTime(item.createdAt) }}</span>
          </div>

          <p class="moderation-admin__title">{{ itemTitle(item) }}</p>
          <p v-if="item.excerpt" class="moderation-admin__excerpt">{{ item.excerpt }}</p>

          <div class="moderation-admin__meta">
            <span>
              作者：{{ item.author.nickname }}
              <template v-if="item.author.studentId">（{{ item.author.studentId }}）</template>
            </span>
            <span v-if="item.author.schoolName">{{ item.author.schoolName }}</span>
            <span>提交时间：{{ formatTime(item.createdAt) }}</span>
          </div>

          <p v-if="item.moderation" class="moderation-admin__reason">
            命中原因：{{ reasonText(item) }}
            <span v-if="item.moderation.reasonCode" class="moderation-admin__code">
              {{ item.moderation.reasonCode }}
            </span>
            <span class="moderation-admin__source">{{ sourceLabel(item.moderation.source) }}</span>
          </p>

          <p v-if="item.review" class="moderation-admin__review">
            处置结果：{{ actionLabel(item.review.action) }}
            <template v-if="item.review.reviewedAt">
              · {{ formatTime(item.review.reviewedAt) }}
            </template>
            <template v-if="item.review.reason">
              · 理由：{{ item.review.reason }}
            </template>
          </p>

          <div class="moderation-admin__actions">
            <template v-if="item.status === 'PENDING'">
              <el-button
                size="small"
                round
                type="primary"
                :loading="submittingId === item.id && submittingAction === 'APPROVE'"
                :disabled="Boolean(submittingId)"
                @click="handleApprove(item)"
              >
                通过
              </el-button>
              <el-button
                size="small"
                round
                type="danger"
                plain
                :disabled="Boolean(submittingId)"
                @click="openReasonDialog(item, 'REJECT')"
              >
                驳回
              </el-button>
            </template>
            <template v-else-if="item.status === 'PUBLISHED'">
              <el-button
                size="small"
                round
                type="danger"
                plain
                :loading="submittingId === item.id && submittingAction === 'HIDE'"
                :disabled="Boolean(submittingId)"
                @click="openReasonDialog(item, 'HIDE')"
              >
                隐藏
              </el-button>
            </template>
            <span v-else class="moderation-admin__done">该内容已处置</span>
          </div>
        </li>
      </ul>

      <div v-if="total > pageSize" class="moderation-admin__pager">
        <el-pagination
          layout="prev, pager, next"
          :total="total"
          :page-size="pageSize"
          :current-page="page"
          @current-change="load"
        />
      </div>
    </section>

    <el-dialog
      v-model="reasonDialog.visible"
      :title="reasonDialog.action === 'HIDE' ? '隐藏内容' : '驳回内容'"
      width="480px"
      append-to-body
      @closed="resetReasonDialog"
    >
      <p class="moderation-admin__dialog-target">{{ dialogTargetText }}</p>
      <el-input
        v-model="reasonDialog.reason"
        type="textarea"
        :rows="4"
        maxlength="200"
        show-word-limit
        placeholder="请填写理由（1–200 字），会展示给作者"
      />
      <p v-if="reasonError" class="moderation-admin__error" role="alert">{{ reasonError }}</p>
      <template #footer>
        <el-button @click="reasonDialog.visible = false">取消</el-button>
        <el-button
          type="danger"
          :loading="Boolean(submittingId)"
          @click="submitReasonDialog"
        >
          确认{{ reasonDialog.action === 'HIDE' ? '隐藏' : '驳回' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 内容审核（/admin/moderation，SCHOOL_ADMIN 及以上）
 * -------------------------------------------------
 * - 队列接口只接受 PENDING / PUBLISHED / REMOVED；「已驳回 / 已隐藏」属于
 *   REMOVED 的细分，前端按 `review.action` 过滤；
 * - SCHOOL_ADMIN 不展示学校筛选，范围由后端按角色收敛；
 * - 驳回 / 隐藏必须填理由：前端校验 1–200 字，后端 422 兜底；
 * - 80008 单独提示「已被其他管理员处理」，并自动刷新队列。
 */
import { computed, onMounted, reactive, ref } from 'vue'

import {
  MODERATION_STATUS_FILTERS,
  describeModerationError,
  describeReasonCode,
  describeStatusLabel,
  listModerationQueue,
  reviewModerationItem,
} from '@/api/moderation'
import { useAdminAccess } from '@/composables/useAdminAccess'
import { SCHOOL_OPTIONS } from '@/constants/schools'

const CONTENT_TYPE_OPTIONS = [
  { label: '帖子', value: 'POST' },
  { label: '评论', value: 'COMMENT' },
]

const ACTION_LABELS = { APPROVE: '通过', REJECT: '驳回', HIDE: '隐藏' }
const SOURCE_LABELS = { rule: '规则审核', llm: '模型审核', hybrid: '混合审核' }

const { isSuperAdmin, checkAdminAccess } = useAdminAccess()

const scopeText = computed(() =>
  isSuperAdmin.value ? '全部学校（超级管理员）' : '仅本校（学校管理员）',
)

const contentType = ref('POST')
const statusFilter = ref('PENDING')
const schoolFilter = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const loading = ref(false)
const errorMessage = ref('')
const actionError = ref('')
const submittingId = ref('')
const submittingAction = ref('')

const reasonDialog = reactive({ visible: false, item: null, action: 'REJECT', reason: '' })
const reasonError = ref('')

const dialogTargetText = computed(() => {
  const item = reasonDialog.item
  if (!item) return ''
  const type = item.contentType === 'POST' ? '帖子' : '评论'
  const title = item.contentType === 'POST' ? item.title : item.postTitle
  const label = title ? `《${title}》` : '该内容'
  return `即将${reasonDialog.action === 'HIDE' ? '隐藏' : '驳回'}${type}${label}，理由会展示给作者。`
})

function itemTitle(item) {
  if (item.contentType === 'POST') return item.title || '（无标题帖子）'
  return item.postTitle ? `评论于《${item.postTitle}》` : '评论'
}

function statusClass(item) {
  if (item.status === 'PENDING') return 'moderation-admin__status--pending'
  if (item.status === 'PUBLISHED') return 'moderation-admin__status--published'
  return 'moderation-admin__status--removed'
}

function reasonText(item) {
  const moderation = item.moderation
  if (!moderation) return ''
  return moderation.reasonText || describeReasonCode(moderation.reasonCode) || '命中社区规范'
}

function sourceLabel(source) {
  return SOURCE_LABELS[source] || (source ? source : '')
}

function actionLabel(action) {
  return ACTION_LABELS[action] || '已处置'
}

function formatTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

/** 「已驳回 / 已隐藏」需要拉全量 REMOVED 后按 review.action 细分 */
async function fetchRemovedSubset(action, targetPage) {
  const collected = []
  let nextPage = 1
  let hasNext = true
  while (hasNext && nextPage <= 8) {
    const result = await listModerationQueue(contentType.value, {
      status: 'REMOVED',
      schoolCode: schoolFilter.value,
      page: nextPage,
      pageSize: 50,
    })
    collected.push(...result.items)
    hasNext = result.hasNext
    nextPage += 1
  }
  const filtered = collected.filter((item) => item.review?.action === action)
  const start = (targetPage - 1) * pageSize
  return {
    items: filtered.slice(start, start + pageSize),
    page: targetPage,
    pageSize,
    total: filtered.length,
    hasNext: start + pageSize < filtered.length,
  }
}

async function fetchQueue(targetPage) {
  const filterDef =
    MODERATION_STATUS_FILTERS.find((item) => item.value === statusFilter.value) ||
    MODERATION_STATUS_FILTERS[0]
  if (filterDef.value === 'REJECT' || filterDef.value === 'HIDE') {
    return fetchRemovedSubset(filterDef.value, targetPage)
  }
  return listModerationQueue(contentType.value, {
    status: filterDef.status,
    schoolCode: schoolFilter.value,
    page: targetPage,
    pageSize,
  })
}

async function load(targetPage = 1) {
  if (loading.value) return
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await fetchQueue(targetPage)
    items.value = result.items
    total.value = result.total
    page.value = result.page
  } catch (error) {
    items.value = []
    total.value = 0
    errorMessage.value = describeModerationError(error)
  } finally {
    loading.value = false
  }
}

async function refreshAfterAction() {
  const nextPage = items.value.length <= 1 && page.value > 1 ? page.value - 1 : page.value
  await load(nextPage)
}

async function performAction(item, action, reason) {
  submittingId.value = item.id
  submittingAction.value = action
  actionError.value = ''
  try {
    await reviewModerationItem(item.contentType, item.id, { action, reason })
    ElMessage.success(`${ACTION_LABELS[action]}成功，列表已更新`)
    reasonDialog.visible = false
    await refreshAfterAction()
  } catch (error) {
    actionError.value = describeModerationError(error)
    ElMessage.error(actionError.value)
    if (error?.code === 80008) {
      reasonDialog.visible = false
      await load(page.value)
    }
  } finally {
    submittingId.value = ''
    submittingAction.value = ''
  }
}

async function handleApprove(item) {
  try {
    await ElMessageBox.confirm(
      `确认通过这条${item.contentType === 'POST' ? '帖子' : '评论'}？通过后将对其他同学可见。`,
      '通过内容',
      { type: 'warning', confirmButtonText: '确认通过', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await performAction(item, 'APPROVE', '')
}

function openReasonDialog(item, action) {
  actionError.value = ''
  reasonError.value = ''
  reasonDialog.item = item
  reasonDialog.action = action
  reasonDialog.reason = ''
  reasonDialog.visible = true
}

function resetReasonDialog() {
  reasonDialog.item = null
  reasonDialog.reason = ''
  reasonError.value = ''
}

async function submitReasonDialog() {
  const reason = reasonDialog.reason.trim()
  if (!reason) {
    reasonError.value = '请填写理由后再提交'
    return
  }
  if (reason.length > 200) {
    reasonError.value = '理由不能超过 200 字'
    return
  }
  const action = reasonDialog.action
  const item = reasonDialog.item
  if (!item || submittingId.value) return

  try {
    await ElMessageBox.confirm(
      `确认${action === 'HIDE' ? '隐藏' : '驳回'}这条内容？理由：${reason}`,
      `${action === 'HIDE' ? '隐藏' : '驳回'}确认`,
      { type: 'warning', confirmButtonText: `确认${action === 'HIDE' ? '隐藏' : '驳回'}` },
    )
  } catch {
    return
  }
  await performAction(item, action, reason)
}

onMounted(async () => {
  await checkAdminAccess()
  load(1)
})
</script>

<style scoped>
.moderation-admin__panel {
  padding: var(--space-4);
}

.moderation-admin__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-3);
}

.moderation-admin__scope {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
  font-size: 13px;
  color: var(--color-label-secondary);
}

.moderation-admin__scope-label {
  color: var(--color-label-tertiary);
}

.moderation-admin__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.moderation-admin__select {
  width: 130px;
}

.moderation-admin__error {
  margin: var(--space-2) 0;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.moderation-admin__loading {
  padding: var(--space-4) 0;
  font-size: 13px;
  text-align: center;
  color: var(--color-label-secondary);
}

.moderation-admin__empty {
  padding: var(--space-4) 0;
  text-align: center;
}

.moderation-admin__empty-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.moderation-admin__empty-desc {
  margin-top: 4px;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.moderation-admin__items {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.moderation-admin__item {
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.moderation-admin__item-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.moderation-admin__type {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.moderation-admin__status {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 17px;
  color: var(--color-label-secondary);
  background-color: var(--color-material);
}

.moderation-admin__status--pending {
  color: var(--color-warning);
}

.moderation-admin__status--published {
  color: var(--color-success);
}

.moderation-admin__status--removed {
  color: var(--color-danger);
}

.moderation-admin__school,
.moderation-admin__time {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.moderation-admin__time {
  margin-left: auto;
}

.moderation-admin__title {
  margin-top: var(--space-2);
  font-size: 14px;
  font-weight: 600;
  line-height: 20px;
  color: var(--color-label);
  word-break: break-word;
}

.moderation-admin__excerpt {
  margin-top: 4px;
  font-size: 13px;
  line-height: 19px;
  color: var(--color-label-secondary);
  white-space: pre-wrap;
  word-break: break-word;
}

.moderation-admin__meta {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  margin-top: 6px;
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.moderation-admin__reason,
.moderation-admin__review {
  margin-top: 6px;
  font-size: 12px;
  line-height: 17px;
  color: var(--color-label-secondary);
  word-break: break-word;
}

.moderation-admin__reason {
  color: var(--color-warning);
}

.moderation-admin__review {
  color: var(--color-danger);
}

.moderation-admin__code {
  margin-left: 4px;
  padding: 0 6px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill);
}

.moderation-admin__source {
  margin-left: 4px;
  color: var(--color-label-tertiary);
}

.moderation-admin__actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.moderation-admin__done {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.moderation-admin__pager {
  display: flex;
  justify-content: center;
  margin-top: var(--space-3);
}

.moderation-admin__dialog-target {
  margin-bottom: var(--space-2);
  font-size: 13px;
  line-height: 19px;
  color: var(--color-label-secondary);
}
</style>
