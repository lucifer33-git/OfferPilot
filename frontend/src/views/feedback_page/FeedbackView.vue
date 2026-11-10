<template>
  <div class="page page--editorial feedback">
    <PageTitle
      eyebrow="Feedback · 反馈"
      title="告诉我们哪里不对、哪里可以更好。"
      description="功能建议、问题反馈、内容纠错都欢迎。提交后会记录你当时的页面路径，便于定位问题。"
    />

    <section class="surface-card feedback__form-card">
      <h2 class="text-title-2 feedback__heading">提交反馈</h2>

      <div v-if="submitted" class="feedback__receipt" role="status">
        <p class="feedback__receipt-title">提交成功，感谢你的反馈。</p>
        <p class="feedback__receipt-desc">
          回执编号：{{ receipt?.id || '已记录' }}
        </p>
        <p v-if="!loggedIn" class="feedback__receipt-desc">
          游客提交仅显示回执；登录后可查看处理进度。
        </p>
        <el-button round @click="resetForm">再提交一条</el-button>
      </div>

      <el-form
        v-else
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="feedback__form"
        @submit.prevent="handleSubmit"
      >
        <el-form-item label="反馈类型" prop="type">
          <el-select v-model="form.type" placeholder="请选择反馈类型" class="feedback__select">
            <el-option
              v-for="item in FEEDBACK_TYPES"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="反馈内容" prop="content">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="5"
            :maxlength="FEEDBACK_CONTENT_MAX"
            show-word-limit
            :placeholder="contentPlaceholder"
          />
        </el-form-item>

        <el-form-item label="联系方式（可选）" prop="contact">
          <el-input
            v-model="form.contact"
            :maxlength="FEEDBACK_CONTACT_MAX"
            placeholder="手机号或邮箱，便于我们回访"
            autocomplete="off"
          />
        </el-form-item>

        <p class="feedback__source">来源页面：{{ sourcePath }}（自动记录）</p>

        <p v-if="errorMessage" class="feedback__error" role="alert">{{ errorMessage }}</p>

        <div class="feedback__actions">
          <el-button type="primary" round :loading="submitting" native-type="submit">
            提交反馈
          </el-button>
        </div>
      </el-form>
    </section>

    <section v-if="loggedIn" class="surface-card feedback__list">
      <div class="feedback__list-header">
        <h2 class="text-title-2 feedback__heading">我的反馈</h2>
        <el-button text :loading="listLoading" @click="loadMine(1)">刷新</el-button>
      </div>

      <p v-if="listError" class="feedback__error" role="alert">{{ listError }}</p>

      <div v-else-if="!mine.items.length && !listLoading" class="feedback__empty">
        <p class="feedback__empty-title">还没有提交过反馈</p>
        <p class="feedback__empty-desc">提交后可以在这里看到处理状态。</p>
      </div>

      <ul v-else class="feedback__items">
        <li v-for="item in mine.items" :key="item.id" class="feedback__item">
          <div class="feedback__item-head">
            <span class="feedback__type">{{ item.typeLabel }}</span>
            <span class="feedback__status" :class="`feedback__status--${item.status.toLowerCase()}`">
              {{ item.statusLabel }}
            </span>
            <span v-if="item.createdAt" class="feedback__time">{{ formatTime(item.createdAt) }}</span>
          </div>
          <p class="feedback__content">{{ item.content }}</p>
          <p v-if="item.pagePath" class="feedback__path">来源页面：{{ item.pagePath }}</p>
          <p v-if="item.handlerNote" class="feedback__note">处理说明：{{ item.handlerNote }}</p>
        </li>
      </ul>

      <div v-if="mine.items.length < mine.total" class="feedback__more">
        <el-button round :loading="listLoading" @click="loadMine(mine.page + 1)">
          加载更多
        </el-button>
      </div>
    </section>

    <p v-else class="feedback__guest-note">
      以上为游客提交方式；登录后可以查看自己提交过的反馈及处理状态。
    </p>
  </div>
</template>

<script setup>
/**
 * 用户反馈页（/feedback）
 * -------------------------------------------------
 * - 游客可提交，仅显示回执；登录用户额外展示自己的反馈列表与状态；
 * - 类型 / 内容 / 联系方式与来源页面按 api/feedback.js 的适配层提交；
 * - 失败按错误码给出具体原因，不统一提示「提交失败」。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'

import {
  FEEDBACK_CONTACT_MAX,
  FEEDBACK_CONTENT_MAX,
  FEEDBACK_CONTENT_MIN,
  FEEDBACK_TYPES,
  describeFeedbackError,
  listMyFeedback,
  submitFeedback,
} from '@/api/feedback'
import { getToken } from '@/composables/useAuth'

const route = useRoute()
const formRef = ref(null)
const submitting = ref(false)
const submitted = ref(false)
const receipt = ref(null)
const errorMessage = ref('')

const loggedIn = ref(Boolean(getToken()))

const form = reactive({
  type: 'FEATURE_SUGGESTION',
  content: '',
  contact: '',
})

/** 选「其他」时，反馈内容的占位文案换成引导填写具体问题 */
const contentPlaceholder = computed(() =>
  form.type === 'OTHER'
    ? '请输入你需要反馈的问题'
    : '请描述具体情况：在哪一步、期望是什么、实际发生了什么。',
)

const rules = {
  type: [{ required: true, message: '请选择反馈类型', trigger: 'change' }],
  content: [
    { required: true, message: '请填写反馈内容', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        const content = String(value || '').trim()
        if (!content) {
          callback(new Error('请填写反馈内容'))
          return
        }
        if (content.length < FEEDBACK_CONTENT_MIN) {
          callback(new Error(`反馈内容至少 ${FEEDBACK_CONTENT_MIN} 个字`))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

/** 自动带上来源页面：优先 ?from=，其次同源 referrer；不回传 /feedback 自身 */
const sourcePath = computed(() => {
  const from = route.query.from
  if (typeof from === 'string' && from.startsWith('/') && !from.startsWith('/feedback')) {
    return from
  }
  if (typeof document !== 'undefined' && document.referrer) {
    try {
      const url = new URL(document.referrer)
      if (url.origin === window.location.origin && url.pathname !== '/feedback') {
        return `${url.pathname}${url.search}`
      }
    } catch {
      // referrer 非法时忽略
    }
  }
  return '/'
})

async function handleSubmit() {
  if (submitting.value) return
  errorMessage.value = ''
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    const result = await submitFeedback({
      type: form.type,
      content: form.content,
      contact: form.contact,
      pagePath: sourcePath.value,
    })
    receipt.value = result
    submitted.value = true
    if (loggedIn.value) loadMine(1)
  } catch (error) {
    errorMessage.value = describeFeedbackError(error)
  } finally {
    submitting.value = false
  }
}

function resetForm() {
  submitted.value = false
  receipt.value = null
  errorMessage.value = ''
  form.content = ''
  form.contact = ''
}

/* ---------- 我的反馈（仅登录用户） ---------- */

const mine = reactive({ items: [], total: 0, page: 1, pageSize: 10 })
const listLoading = ref(false)
const listError = ref('')

async function loadMine(page = 1) {
  if (!loggedIn.value || listLoading.value) return
  listLoading.value = true
  listError.value = ''
  try {
    const result = await listMyFeedback({ page, pageSize: mine.pageSize })
    mine.items = page === 1 ? result.items : [...mine.items, ...result.items]
    mine.total = result.total
    mine.page = result.page
  } catch (error) {
    listError.value = describeFeedbackError(error)
  } finally {
    listLoading.value = false
  }
}

function formatTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

onMounted(() => {
  loggedIn.value = Boolean(getToken())
  if (loggedIn.value) loadMine(1)
})
</script>

<style scoped>
.feedback {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.feedback__form-card,
.feedback__list {
  padding: var(--space-4);
}

.feedback__heading {
  margin-bottom: var(--space-3);
}

.feedback__form {
  max-width: 720px;
}

.feedback__select {
  width: 240px;
  max-width: 100%;
}

.feedback__source {
  margin: 0 0 var(--space-3);
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.feedback__error {
  margin: var(--space-1) 0 var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.feedback__actions {
  display: flex;
  justify-content: flex-end;
}

.feedback__receipt {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.feedback__receipt-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.feedback__receipt-desc {
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-secondary);
}

.feedback__list-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
}

.feedback__empty {
  padding: var(--space-4) 0;
  text-align: center;
}

.feedback__empty-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.feedback__empty-desc {
  margin-top: 4px;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.feedback__items {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.feedback__item {
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.feedback__item-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.feedback__type {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.feedback__status {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 17px;
  color: var(--color-label-secondary);
  background-color: var(--color-material);
}

.feedback__status--new {
  color: var(--color-accent);
}

.feedback__status--processing {
  color: var(--color-warning, var(--color-accent));
}

.feedback__status--resolved {
  color: var(--color-success, #34c759);
}

.feedback__status--closed {
  color: var(--color-label-tertiary);
}

.feedback__time {
  margin-left: auto;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.feedback__content {
  margin-top: var(--space-2);
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label);
  white-space: pre-wrap;
  word-break: break-word;
}

.feedback__path,
.feedback__note {
  margin-top: 4px;
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.feedback__more {
  display: flex;
  justify-content: center;
  margin-top: var(--space-3);
}

.feedback__guest-note {
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-secondary);
}
</style>
