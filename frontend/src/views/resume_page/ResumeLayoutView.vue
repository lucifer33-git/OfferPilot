<template>
  <div class="page resume">
    <PageTitle
      title="简历排版"
      description="选择模板后即可生成，生成前可用下方预览校对；资料与目标岗位在个人中心维护。"
    >
      <template #actions>
        <el-button :loading="generating" @click="handleGenerate">
          {{ task && !succeeded ? '重新生成' : '生成简历' }}
        </el-button>
        <el-button :disabled="!succeeded" :loading="downloading === 'tex'" @click="handleDownload('tex')">
          <FileCode2 :size="16" />
          下载 .tex
        </el-button>
        <el-button
          type="primary"
          :disabled="!succeeded"
          :loading="downloading === 'pdf'"
          @click="handleDownload('pdf')"
        >
          <FileDown :size="16" />
          导出 PDF
        </el-button>
      </template>
    </PageTitle>

    <!-- 资料完整度提示：只在低于阈值时出现，不拦截生成 -->
    <div v-if="needsProfileImprove" class="resume__notice" role="status">
      <div class="resume__notice-text">
        <span class="resume__notice-title">简历内容可能不完整，建议先完善资料</span>
        <span class="resume__notice-meta">当前资料完整度 {{ profileCompleteness }}%</span>
      </div>
      <RouterLink class="resume__notice-link" :to="{ name: 'user-center' }">
        去完善资料
      </RouterLink>
    </div>

    <!-- 轻量进度：只描述当前状态，不是需要逐步完成的流程 -->
    <div class="surface-card resume__progress" role="status">
      <span class="resume__progress-dot" :class="progressTone" aria-hidden="true" />
      <div class="resume__progress-text">
        <span class="resume__progress-label">{{ progressLabel }}</span>
        <span class="resume__progress-hint">顶部「生成简历」随时可用，不需要按顺序完成步骤。</span>
      </div>
    </div>

    <!-- 模板选择：GET /api/v1/resume-templates → data.templates[] -->
    <section class="surface-card resume__templates">
      <SectionHeader
        title="选择模板"
        description="模板由接口返回；preview_url 暂为 null，缩略图用版式骨架占位。"
      />

      <div v-if="templatesLoading" class="resume__template-grid">
        <div v-for="n in 4" :key="n" class="tpl-card is-skeleton">
          <el-skeleton :rows="4" animated />
        </div>
      </div>

      <div v-else-if="templatesError" class="resume__inline-state">
        <p class="resume__inline-text">{{ templatesError }}</p>
        <el-button @click="loadTemplates">重试</el-button>
      </div>

      <div v-else-if="!templates.length" class="resume__inline-state">
        <p class="resume__inline-text">模板服务未返回可用模板，请稍后重试。</p>
        <el-button @click="loadTemplates">重试</el-button>
      </div>

      <div v-else class="resume__template-grid">
        <button
          v-for="tpl in templates"
          :key="tpl.template_id"
          class="tpl-card"
          :class="{ 'is-selected': selectedTemplateId === tpl.template_id }"
          type="button"
          :aria-pressed="selectedTemplateId === tpl.template_id"
          @click="selectedTemplateId = tpl.template_id"
        >
          <span class="tpl-card__preview" aria-hidden="true">
            <span class="tpl-card__sheet" :class="{ 'is-split': tpl.columns === 2 }">
              <span class="tpl-card__bar" />
              <span class="tpl-card__body">
                <span class="tpl-card__col">
                  <i v-for="n in 5" :key="`a-${n}`" />
                </span>
                <span v-if="tpl.columns === 2" class="tpl-card__col">
                  <i v-for="n in 4" :key="`b-${n}`" />
                </span>
              </span>
            </span>
            <span v-if="selectedTemplateId === tpl.template_id" class="tpl-card__check">
              <Check :size="14" />
            </span>
          </span>

          <span class="tpl-card__head">
            <span class="tpl-card__name">{{ tpl.name }}</span>
            <span v-if="tpl.recommended" class="tpl-card__badge">推荐</span>
          </span>
          <span class="tpl-card__scenario">{{ tpl.scenario }}</span>
          <span class="tpl-card__desc">{{ tpl.description }}</span>
          <span class="tpl-card__meta">{{ tpl.columns === 2 ? '双栏' : '单栏' }}</span>
        </button>
      </div>
    </section>

    <!-- 生成任务：显式状态（排队 / 生成中 / 完成 / 失败），不是无限转圈 -->
    <section class="surface-card resume__generate">
      <SectionHeader
        title="生成简历"
        description="点击右上角「生成简历」提交异步任务；任务状态由 GET /resumes/{task_id} 轮询。"
      />

      <div v-if="createError" class="resume__inline-state">
        <p class="resume__inline-text">{{ createError }}</p>
        <el-button type="primary" @click="handleGenerate">重试</el-button>
      </div>

      <p v-else-if="!task" class="resume__generate-idle">
        当前选择：{{ selectedTemplateName || '尚未选择模板' }}。生成后会显示编译进度与下载入口。
      </p>

      <template v-else>
        <el-progress
          :percentage="progressPercent"
          :status="progressStatus"
          :stroke-width="8"
          :show-text="false"
        />
        <div class="resume__status-line">
          <span class="resume__status-text">{{ statusText }}</span>
          <span v-if="generating" class="resume__status-meta">
            已等待 {{ elapsedSeconds }} 秒 · 第 {{ pollCount }} 次状态查询
          </span>
        </div>

        <el-alert
          v-if="failed"
          class="resume__alert"
          type="error"
          :closable="false"
          show-icon
          :title="failureReason"
          description="每次重试会使用新的幂等键，不会重复扣额度。"
        />

        <div v-if="failed" class="resume__retry">
          <el-button type="primary" @click="handleGenerate">重试</el-button>
        </div>

        <div v-else-if="succeeded" class="resume__artifacts">
          <div v-for="artifact in task.artifacts" :key="artifact.file_type" class="resume__artifact">
            <span class="resume__artifact-name">
              {{ artifact.file_type === 'PDF' ? 'PDF 成品' : 'LaTeX 源文件（.tex）' }}
            </span>
            <span class="resume__artifact-size">
              {{ artifact.file_type }} · {{ formatSize(artifact.size_bytes) }}
            </span>
          </div>
          <p class="resume__artifact-hint">
            PDF 与 .tex 均在页面右上角提供下载入口{{ quotaNote ? `；本次生成后剩余额度 ${quotaNote} 次` : '' }}。
          </p>
        </div>
      </template>
    </section>

    <!-- 预览工作区：左侧大纲 + 中间 A4 画布 + 右侧检查器（mock 预览样本） -->
    <div v-if="loading" class="surface-card resume__state">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="error" class="surface-card resume__state">
      <el-result icon="warning" title="简历预览加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!resume" class="surface-card resume__state">
      <EmptyState
        title="预览样本暂不可用"
        description="真实模式暂未提供简历预览数据；模板选择、生成与下载不受影响。"
        :icon="FileText"
      />
    </div>

    <div v-else class="resume__workspace">
      <ResumeOutline class="resume__outline" :resume="resume" />
      <ResumeCanvas class="resume__canvas" :resume="resume" />
      <ResumeInspector class="resume__inspector" :resume="resume" />
    </div>
  </div>
</template>

<script setup>
/**
 * 简历排版（规划文档 §4.6 P-10 / §9.5，模板 T5）
 * -------------------------------------------------
 * 1. 模板：GET /api/v1/resume-templates → data.templates[]，卡片选中态明确；
 *    preview_url 恒为 null，缩略图用 CSS 版式骨架，不引入假预览图。
 * 2. 生成：POST /resumes（Idempotency-Key）→ 轮询 GET /resumes/{task_id}，
 *    显式展示 QUEUED / PROCESSING / SUCCEEDED / FAILED / TIMEOUT 与已用时；
 *    失败给可读原因与重试，不会无限转圈。
 * 3. 下载：PDF 与 .tex 各一个入口，走文件流接口（不是 JSON 信封）。
 * 4. 三栏工作区仍消费 mock 预览样本；真实模式预览为空不影响生成链路。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { Check, FileCode2, FileDown, FileText } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getMyProfile } from '@/api/profile'
import { getResume } from '@/api/resources'
import {
  createResumeTask,
  downloadResumeFile,
  getResumeTask,
  getResumeTemplates,
} from '@/api/resume'
import { useAsyncData } from '@/composables/useAsyncData'
import { getToken } from '@/composables/useAuth'
import { useAuthGuard } from '@/composables/useAuthGuard'
import ResumeOutline from './components/ResumeOutline.vue'
import ResumeCanvas from './components/ResumeCanvas.vue'
import ResumeInspector from './components/ResumeInspector.vue'

/** 轮询间隔与上限：30 次 × 2s ≈ 60s，超时后给可读失败而不是一直转圈 */
const POLL_INTERVAL_MS = 2000
const MAX_POLLS = 30

const STATUS_TEXT = {
  QUEUED: '排队中：等待编译资源',
  PROCESSING: '生成中：LaTeX 正在编译',
  SUCCEEDED: '已完成：PDF 与 .tex 已就绪',
  FAILED: '生成失败',
  TIMEOUT: '生成超时',
}

const { requireAuth } = useAuthGuard()
const { data: resume, loading, error, load } = useAsyncData(getResume, null)
const router = useRouter()

/* ---------------- 模板列表 ---------------- */
const templates = ref([])
const templatesLoading = ref(false)
const templatesError = ref('')
const selectedTemplateId = ref('')

const selectedTemplateName = computed(
  () => templates.value.find((item) => item.template_id === selectedTemplateId.value)?.name || '',
)

async function loadTemplates() {
  templatesLoading.value = true
  templatesError.value = ''
  try {
    const list = await getResumeTemplates()
    templates.value = Array.isArray(list) ? list : []
    const stillExists = templates.value.some(
      (item) => item.template_id === selectedTemplateId.value,
    )
    if (!stillExists) {
      const recommended = templates.value.find((item) => item.recommended)
      selectedTemplateId.value = recommended?.template_id || templates.value[0]?.template_id || ''
    }
  } catch (err) {
    // 与「暂无模板」区分：接口失败时明确提示服务不可用
    templatesError.value = err?.message || '模板服务不可用，请稍后重试'
    templates.value = []
  } finally {
    templatesLoading.value = false
  }
}

/* ---------------- 异步生成任务 ---------------- */
const task = ref(null)
const polling = ref(false)
const createError = ref('')
const elapsedSeconds = ref(0)
const pollCount = ref(0)
const quotaNote = ref(null)
const downloading = ref('')

let pollTimer = null
let elapsedTimer = null
let currentTaskId = ''
let startedAt = 0
let pollFailures = 0

const taskStatus = computed(() => task.value?.status || '')
const generating = computed(
  () => polling.value && ['QUEUED', 'PROCESSING'].includes(taskStatus.value),
)
const succeeded = computed(() => taskStatus.value === 'SUCCEEDED')
const failed = computed(() => ['FAILED', 'TIMEOUT'].includes(taskStatus.value))

const progressPercent = computed(() => {
  if (succeeded.value || failed.value) return 100
  if (taskStatus.value === 'PROCESSING') return 55
  if (taskStatus.value === 'QUEUED') return 15
  return 0
})
const progressStatus = computed(() => {
  if (succeeded.value) return 'success'
  if (failed.value) return 'exception'
  return undefined
})

const statusText = computed(() => STATUS_TEXT[taskStatus.value] || '准备中')
const failureReason = computed(() => {
  const message = task.value?.error?.message
  if (message) return message
  return taskStatus.value === 'TIMEOUT' ? '生成超过 60 秒仍未完成，请重试' : '生成失败，请重试'
})

/* ---------------- 资料完整度 ---------------- */
const PROFILE_COMPLETENESS_THRESHOLD = 60
const profileCompleteness = ref(null)
const profileLoaded = ref(false)

/** 只在拿到明确数值且低于阈值时提示；接口失败不误报 */
const needsProfileImprove = computed(
  () =>
    typeof profileCompleteness.value === 'number' &&
    profileCompleteness.value < PROFILE_COMPLETENESS_THRESHOLD,
)

async function loadProfileCompleteness() {
  if (!getToken()) {
    profileLoaded.value = true
    return
  }
  try {
    const profile = await getMyProfile()
    const value = Number(profile?.profile_completeness)
    profileCompleteness.value = Number.isFinite(value) ? Math.round(value) : null
  } catch {
    profileCompleteness.value = null
  } finally {
    profileLoaded.value = true
  }
}

async function ensureProfileLoaded() {
  if (!profileLoaded.value) await loadProfileCompleteness()
}

/** 轻量进度：描述当前状态，不暗示必须逐步完成 */
const progressLabel = computed(() => {
  if (failed.value) return '生成失败，可重试'
  if (succeeded.value) return '简历已生成，可预览与导出'
  if (generating.value) return '正在生成，请稍候'
  if (task.value) return '任务已提交，等待结果'
  if (selectedTemplateId.value) return '模板已选择，可随时生成'
  return '尚未选择模板'
})

const progressTone = computed(() => {
  if (failed.value) return 'is-error'
  if (succeeded.value) return 'is-success'
  if (generating.value || task.value) return 'is-active'
  return 'is-idle'
})

function clearTimers() {
  if (pollTimer) clearTimeout(pollTimer)
  if (elapsedTimer) clearInterval(elapsedTimer)
  pollTimer = null
  elapsedTimer = null
}

function stopPolling() {
  polling.value = false
  clearTimers()
}

function failLocally(message) {
  stopPolling()
  task.value = {
    ...task.value,
    status: 'TIMEOUT',
    error: { code: 'CLIENT_POLL_TIMEOUT', message, retryable: true },
  }
}

async function pollOnce() {
  pollCount.value += 1
  try {
    const next = await getResumeTask(currentTaskId)
    pollFailures = 0
    if (!next) throw new Error('任务状态为空')

    if (['SUCCEEDED', 'FAILED', 'TIMEOUT'].includes(next.status)) {
      task.value = next
      stopPolling()
      if (next.status === 'SUCCEEDED') ElMessage.success('简历生成完成，PDF 与 .tex 已就绪')
      return
    }

    task.value = next

    if (pollCount.value >= MAX_POLLS) {
      failLocally('生成超过 60 秒仍未完成，请重试')
      return
    }

    pollTimer = setTimeout(pollOnce, POLL_INTERVAL_MS)
  } catch (err) {
    // 单次查询失败先重试；连续 3 次失败才终止，避免网络抖动误判
    pollFailures += 1
    if (pollFailures >= 3) {
      failLocally(err?.message || '任务状态查询失败，请检查网络后重试')
      return
    }
    pollTimer = setTimeout(pollOnce, POLL_INTERVAL_MS + 1000)
  }
}

function startPolling(taskId) {
  stopPolling()
  currentTaskId = taskId
  polling.value = true
  pollFailures = 0
  pollCount.value = 0
  elapsedSeconds.value = 0
  startedAt = Date.now()

  elapsedTimer = setInterval(() => {
    elapsedSeconds.value = Math.floor((Date.now() - startedAt) / 1000)
  }, 1000)

  pollTimer = setTimeout(pollOnce, 800)
}

/** 错误码 → 可读文案（创建任务阶段） */
function describeCreateError(err) {
  if (err?.code === 10004) return '操作过于频繁，请稍后再试'
  if (err?.code === 40101) return '登录状态已失效，请重新登录'
  return err?.message || '生成任务提交失败，请稍后重试'
}

async function submitGeneration() {
  if (generating.value) return
  if (!selectedTemplateId.value) {
    ElMessage.warning('请先选择一个模板')
    return
  }

  stopPolling()
  createError.value = ''
  task.value = null
  quotaNote.value = null

  try {
    const created = await createResumeTask({
      title: resume.value?.name ? `${resume.value.name}的简历` : '我的简历',
      templateId: selectedTemplateId.value,
    })
    if (!created?.task_id) {
      createError.value = '任务创建失败：接口未返回任务 ID'
      return
    }
    quotaNote.value = created.quota_remaining ?? null
    task.value = {
      task_id: created.task_id,
      status: created.status || 'QUEUED',
      artifacts: [],
      error: null,
    }
    startPolling(created.task_id)
  } catch (err) {
    createError.value = describeCreateError(err)
  }
}

function handleGenerate() {
  requireAuth(async () => {
    await ensureProfileLoaded()

    // 资料不完整时确认一次；不硬拦，确认后照常生成
    if (needsProfileImprove.value) {
      try {
        await ElMessageBox.confirm(
          `当前资料完整度仅 ${profileCompleteness.value}%，生成的简历可能缺少经历、项目与技能内容。仍要继续吗？`,
          '资料还不完整',
          {
            confirmButtonText: '仍然生成',
            cancelButtonText: '去完善资料',
            type: 'warning',
            distinguishCancelAndClose: true,
          },
        )
      } catch (action) {
        if (action === 'cancel') router.push({ name: 'user-center' })
        return
      }
    }

    await submitGeneration()
  })
}

async function download(type) {
  if (!task.value?.task_id || !succeeded.value) {
    ElMessage.warning('请先生成简历，完成后再下载')
    return
  }
  downloading.value = type
  try {
    const result = await downloadResumeFile(task.value.task_id, type)
    ElMessage.success(`${type === 'pdf' ? 'PDF' : '.tex'} 开始下载`)
    return result
  } catch (err) {
    ElMessage.error(err?.message || '下载失败，请稍后重试')
  } finally {
    downloading.value = ''
  }
}

function handleDownload(type) {
  requireAuth(() => download(type))
}

function formatSize(bytes) {
  if (!bytes) return '大小未知'
  if (bytes < 1024) return `${bytes} B`
  return `${(bytes / 1024).toFixed(1)} KB`
}

onMounted(() => {
  load()
  loadTemplates()
  loadProfileCompleteness()
})

onBeforeUnmount(stopPolling)
</script>

<style scoped>
.resume {
  gap: var(--space-4);
}

.resume__notice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2) var(--space-3);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-control);
  background-color: color-mix(in srgb, var(--color-warning) 10%, transparent);
}

.resume__notice-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.resume__notice-title {
  font-size: 14px;
  line-height: 20px;
  font-weight: 600;
  color: var(--color-label);
}

.resume__notice-meta {
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-secondary);
}

.resume__notice-link {
  font-size: 13px;
  line-height: 18px;
  font-weight: 600;
  color: var(--color-accent);
  white-space: nowrap;
}

.resume__notice-link:hover {
  text-decoration: underline;
}

/* 轻量进度条：一个状态点 + 一句状态，不做成步骤条 */
.resume__progress {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
}

.resume__progress-dot {
  flex: none;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: var(--color-label-tertiary);
}

.resume__progress-dot.is-active {
  background-color: var(--color-accent);
}

.resume__progress-dot.is-success {
  background-color: var(--color-success);
}

.resume__progress-dot.is-error {
  background-color: var(--color-danger);
}

.resume__progress-text {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px var(--space-2);
}

.resume__progress-label {
  font-size: 14px;
  line-height: 20px;
  font-weight: 600;
  color: var(--color-label);
}

.resume__progress-hint {
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.resume__templates,
.resume__generate {
  padding: var(--space-4);
}

.resume__state {
  padding: var(--space-4);
}

.resume__template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--space-3);
}

/* 模板卡片：整圈描边表达选中态，不依赖单边边框 */
.tpl-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: var(--space-2);
  text-align: left;
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-card);
  background-color: var(--color-bg-elevated);
  transition:
    transform 150ms ease,
    border-color 150ms ease,
    background-color 150ms ease;
}

.tpl-card:hover {
  border-color: var(--color-accent);
}

.tpl-card:active {
  transform: scale(0.98);
}

.tpl-card.is-selected {
  border-color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 6%, var(--color-bg-elevated));
}

.tpl-card.is-skeleton {
  pointer-events: none;
}

.tpl-card__preview {
  position: relative;
  display: flex;
  justify-content: center;
  padding: var(--space-2);
  border-radius: calc(var(--radius-card) - var(--space-2));
  background-color: var(--color-fill-secondary);
}

/* 缩略图骨架：局部体现单栏 / 双栏，不依赖外部图片 */
.tpl-card__sheet {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  max-width: 120px;
  aspect-ratio: 3 / 4;
  padding: 6px;
  border-radius: 4px;
  background-color: var(--color-bg-elevated);
  box-shadow: 0 1px 2px rgb(0 0 0 / 8%);
}

.tpl-card__bar {
  height: 7px;
  width: 55%;
  margin: 0 auto 2px;
  border-radius: 2px;
  background-color: color-mix(in srgb, var(--color-accent) 55%, transparent);
}

.tpl-card__body {
  display: grid;
  grid-template-columns: 1fr;
  gap: 6px;
  flex: 1;
}

.tpl-card__sheet.is-split .tpl-card__body {
  grid-template-columns: 1fr 1fr;
}

.tpl-card__col {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.tpl-card__col i {
  display: block;
  height: 3px;
  border-radius: 1px;
  background-color: var(--color-fill);
}

.tpl-card__col i:first-child {
  width: 70%;
  background-color: color-mix(in srgb, var(--color-label-tertiary) 45%, transparent);
}

.tpl-card__check {
  position: absolute;
  top: 6px;
  right: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  color: #fff;
  background-color: var(--color-accent);
}

.tpl-card__head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: var(--space-1);
}

.tpl-card__name {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.tpl-card__badge {
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.tpl-card__scenario {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-secondary);
}

.tpl-card__desc {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.tpl-card__meta {
  margin-top: auto;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.resume__inline-state {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-2) 0;
}

.resume__inline-text {
  font-size: 13px;
  line-height: 20px;
  color: var(--color-danger-ink, var(--color-danger));
}

.resume__generate-idle {
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.resume__status-line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.resume__status-text {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.resume__status-meta {
  font-size: 12px;
  color: var(--color-label-tertiary);
  font-variant-numeric: tabular-nums;
}

.resume__alert {
  margin-top: var(--space-2);
}

.resume__retry {
  margin-top: var(--space-2);
}

.resume__artifacts {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: var(--space-3);
}

.resume__artifact {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-radius: calc(var(--radius-card) - 4px);
  background-color: var(--color-fill-secondary);
}

.resume__artifact-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.resume__artifact-size {
  font-size: 12px;
  color: var(--color-label-tertiary);
  font-variant-numeric: tabular-nums;
}

.resume__artifact-hint {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.resume__workspace {
  display: flex;
  gap: var(--space-4);
  align-items: stretch;
}

/* 三栏比例：240 / 自适应 / 320（§9.5） */
.resume__outline {
  flex: 0 0 220px;
  min-width: 0;
}

.resume__canvas {
  flex: 1;
  min-width: 0;
}

.resume__inspector {
  flex: 0 0 280px;
  min-width: 0;
}

@media (max-width: 1199px) {
  /* 窄屏先变成单列；后续再按需实现 Outline 抽屉与三段 Tab */
  .resume__workspace {
    flex-direction: column;
  }

  .resume__outline,
  .resume__inspector {
    flex: 1 1 auto;
  }
}

@media (prefers-reduced-motion: reduce) {
  .tpl-card {
    transition: none;
  }

  .tpl-card:active {
    transform: none;
  }
}
</style>
