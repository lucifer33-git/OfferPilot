<template>
  <div class="page">
    <PageTitle
      title="学习规划"
      description="按目标岗位的技能差距拆分知识点，每个知识点配套要点总结与练习。"
    >
      <template #actions>
        <el-button type="primary" @click="handleCreate">
          <Plus :size="16" />
          新建计划
        </el-button>
      </template>
    </PageTitle>

    <!-- 计划与资源：数据加载、筛选、分页都在内容组件内 -->
    <StudyPlanContent ref="contentRef" @rebuild="handleRebuild" />

    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="520px"
      append-to-body
      :show-close="phase !== 'generating'"
      :close-on-click-modal="phase !== 'generating'"
      :close-on-press-escape="phase !== 'generating'"
      @closed="handleDialogClosed"
    >
      <el-form v-if="phase === 'form'" label-position="top" @submit.prevent>
        <el-form-item label="目标岗位" required>
          <el-autocomplete
            v-model="form.targetTitle"
            :fetch-suggestions="fetchJobSuggestions"
            placeholder="如：前端开发工程师（可直接输入，也可选常见校招岗位）"
            :maxlength="64"
            clearable
            class="studyplan__job-input"
          />
        </el-form-item>
        <el-form-item label="关注方向">
          <el-checkbox-group v-model="form.focus">
            <el-checkbox v-for="item in STUDY_FOCUS_OPTIONS" :key="item.value" :value="item.value">
              {{ item.label }}
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>
      </el-form>

      <!-- 生成中：明确展示已用时间与当前阶段，而不是一句“加载中” -->
      <div v-else-if="phase === 'generating'" class="studyplan__progress" role="status">
        <el-icon class="is-loading studyplan__progress-icon"><LoaderCircle /></el-icon>
        <p class="studyplan__progress-title">
          {{ inProgress ? '已有生成任务在进行，已为你接入进度' : '正在生成学习规划' }}
        </p>
        <p class="studyplan__progress-meta">
          已用 {{ formatElapsed(elapsed) }}
          <span v-if="generation">· {{ generation.stageLabel }}</span>
        </p>
        <p class="studyplan__hint">
          生成通常需要半分钟到一分钟。刷新后会回到列表，可继续查看该计划的进度；重复提交不会重复生成。
        </p>
      </div>

      <!-- 模板兜底：必须明确标注，不能伪装成模型结果 -->
      <div v-else-if="phase === 'template'" class="studyplan__result">
        <el-alert
          type="warning"
          :closable="false"
          title="本次为模板生成"
          :description="templateMessage"
          show-icon
        />
        <p class="studyplan__hint">
          模板内容来自学习资源库，可以正常使用；如需模型个性化生成，可再试一次。
        </p>
      </div>

      <!-- 失败/超时：给出原因与重试入口 -->
      <div v-else-if="phase === 'failed'" class="studyplan__result">
        <el-alert
          type="error"
          :closable="false"
          :title="failedTimeout ? '生成超时' : '生成失败'"
          :description="failureMessage"
          show-icon
        />
        <p class="studyplan__hint">重试会重新发起一次生成，不会叠加两个并发请求。</p>
      </div>

      <p v-if="errorMessage" class="studyplan__error" role="alert">{{ errorMessage }}</p>
      <p v-if="phase === 'form'" class="studyplan__hint">
        创建计划会消耗额度；系统按画像与目标岗位技能差距拆分知识点，并为每个知识点生成总结与练习。
      </p>

      <template #footer>
        <template v-if="phase === 'form'">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">创建计划</el-button>
        </template>
        <template v-else-if="phase === 'generating'">
          <el-button @click="runInBackground">后台运行，查看列表</el-button>
        </template>
        <template v-else-if="phase === 'template'">
          <el-button @click="openPlan">查看计划</el-button>
          <el-button type="primary" :loading="submitting" @click="retryGenerate">
            重试模型生成
          </el-button>
        </template>
        <template v-else-if="phase === 'failed'">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="submitting" @click="retryGenerate">重试</el-button>
        </template>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 学习规划（规划文档 §4.6 P-05，模板 T2）
 * -------------------------------------------------
 * 创建改为后台生成：POST /study-plans 返回 202 + GENERATING，
 * 页面按 plan.id 轮询详情，区分生成中 / 成功（模型） / 模板兜底 / 失败超时。
 * 同一用户后端互斥，重复提交只会接入已有任务，不会重复消耗 token。
 */
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { LoaderCircle, Plus } from 'lucide-vue-next'

import PageTitle from '@/components/common/PageTitle.vue'
import { isMockMode } from '@/api/market'
import {
  STUDY_FOCUS_OPTIONS,
  createStudyPlan,
  describeGenerationFailure,
  describeStudyError,
  getStudyPlanDetail,
} from '@/api/studyPlans'
import { useAuthGuard } from '@/composables/useAuthGuard'
import StudyPlanContent from './components/StudyPlanContent.vue'

/** 常见校招岗位：只做输入联想，不限制用户自己填写的岗位名 */
const JOB_TITLE_SUGGESTIONS = [
  '前端开发工程师',
  '后端开发工程师',
  '全栈开发工程师',
  '数据分析师',
  '算法工程师',
  '测试开发工程师',
  '金融分析师',
  '会计 / 财务',
  '审计',
  '风险管理',
  '量化研究员',
]
const mockMode = isMockMode()
const { requireAuth } = useAuthGuard()

const POLL_INTERVAL = 2000
// 后端 300 秒超时；前端多留 30 秒兜底，避免轮询永不结束
const CLIENT_TIMEOUT_SECONDS = 330

const contentRef = ref(null)
const dialogVisible = ref(false)
const phase = ref('form')
const submitting = ref(false)
const inProgress = ref(false)
const errorMessage = ref('')
const generation = ref(null)
const elapsed = ref(0)
const activePlanId = ref(null)
const failedTimeout = ref(false)
const failureMessage = ref('')
const templateMessage = ref('')
const form = reactive({ targetTitle: '', focus: ['SKILL_GAP'] })

let pollTimer = null
let tickTimer = null
let startedAt = 0

const dialogTitle = computed(() => {
  if (phase.value === 'generating') return '正在生成学习计划'
  if (phase.value === 'template') return '学习计划已生成'
  if (phase.value === 'failed') return '学习计划生成失败'
  return '新建学习计划'
})

/** 输入联想：空输入时给出全部候选，有关键词时按包含匹配过滤；仍允许自由输入 */
function fetchJobSuggestions(query, callback) {
  const keyword = String(query || '').trim()
  const matched = JOB_TITLE_SUGGESTIONS.filter((item) => !keyword || item.includes(keyword))
  callback(matched.map((value) => ({ value })))
}

function formatElapsed(seconds) {
  const total = Math.max(0, Number(seconds) || 0)
  const minute = Math.floor(total / 60)
  const second = total % 60
  return minute > 0 ? `${minute} 分 ${String(second).padStart(2, '0')} 秒` : `${second} 秒`
}

function stopTimers() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
  if (tickTimer) {
    clearInterval(tickTimer)
    tickTimer = null
  }
}

function handleBeforeUnload(event) {
  event.preventDefault()
  // 现代浏览器用 returnValue 触发确认弹窗
  event.returnValue = ''
}

watch(
  [phase, dialogVisible],
  ([current, visible]) => {
    if (current === 'generating' && visible) {
      window.addEventListener('beforeunload', handleBeforeUnload)
    } else {
      window.removeEventListener('beforeunload', handleBeforeUnload)
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  stopTimers()
  window.removeEventListener('beforeunload', handleBeforeUnload)
})

function resetDialog() {
  stopTimers()
  phase.value = 'form'
  inProgress.value = false
  generation.value = null
  elapsed.value = 0
  activePlanId.value = null
  failedTimeout.value = false
  failureMessage.value = ''
  templateMessage.value = ''
  errorMessage.value = ''
}

function handleCreate() {
  requireAuth(() => {
    // DEV mock 下不提供创建能力；该分支与文案在生产构建中被剔除
    if (import.meta.env.DEV) {
      if (mockMode) {
        ElMessage.info('mock 模式未提供学习规划创建接口，请切换真实模式')
        return
      }
    }
    Object.assign(form, { targetTitle: '', focus: ['SKILL_GAP'] })
    resetDialog()
    dialogVisible.value = true
  })
}

/** 从旧计划入口重建：带出目标岗位，直接进入创建流程 */
function handleRebuild(targetTitle) {
  requireAuth(() => {
    if (!targetTitle) {
      handleCreate()
      return
    }
    resetDialog()
    Object.assign(form, { targetTitle, focus: ['SKILL_GAP'] })
    dialogVisible.value = true
  })
}

function startTimers() {
  stopTimers()
  startedAt = Date.now()
  elapsed.value = 0
  tickTimer = setInterval(() => {
    elapsed.value = Math.floor((Date.now() - startedAt) / 1000)
    if (elapsed.value > CLIENT_TIMEOUT_SECONDS) {
      finishFailed({ errorCode: 'generation_timeout', errorText: '生成超时，请重试' })
    }
  }, 1000)
  pollTimer = setInterval(pollPlan, POLL_INTERVAL)
}

async function pollPlan() {
  if (!activePlanId.value) return
  try {
    const detail = await getStudyPlanDetail(activePlanId.value)
    if (detail.statusRaw === 'ACTIVE') {
      finishSuccess(detail)
      return
    }
    if (detail.statusRaw === 'FAILED') {
      finishFailed(detail.generation)
      return
    }
    if (detail.generation) {
      generation.value = detail.generation
      if (Number.isFinite(detail.generation.elapsedSeconds)) {
        elapsed.value = Math.max(elapsed.value, detail.generation.elapsedSeconds)
      }
    }
  } catch (error) {
    // 网络抖动不中断轮询；只有明确失败才结束
    if (error?.code === 40001) {
      finishFailed({ errorCode: 'not_found', errorText: '计划不存在或已删除' })
    }
  }
}

function finishSuccess(detail) {
  stopTimers()
  activePlanId.value = detail.id
  if (detail.isPlaceholder) {
    phase.value = 'template'
    templateMessage.value =
      detail.templateReasonText || '模型本次不可用，内容来自学习资源库模板，可以正常使用。'
    return
  }
  dialogVisible.value = false
  ElMessage.success('学习计划已生成')
  contentRef.value?.reload(detail.id)
}

function finishFailed(generationInfo) {
  stopTimers()
  phase.value = 'failed'
  failedTimeout.value = generationInfo?.errorCode === 'generation_timeout'
  failureMessage.value = describeGenerationFailure(generationInfo)
}

async function handleSubmit() {
  if (submitting.value || phase.value === 'generating') return
  errorMessage.value = ''
  if (!form.targetTitle.trim()) {
    errorMessage.value = '请填写目标岗位'
    return
  }

  submitting.value = true
  try {
    const result = await createStudyPlan({
      target_job_title: form.targetTitle.trim(),
      focus: form.focus,
    })
    const plan = result.plan
    if (!plan?.id) throw new Error('创建学习计划失败')
    activePlanId.value = plan.id
    inProgress.value = result.inProgress
    generation.value = plan.generation || null
    if (plan.status === 'ACTIVE') {
      // 极端情况下创建即完成，直接走结果分支
      finishSuccess({ id: plan.id, isPlaceholder: plan.is_placeholder, templateReasonText: '' })
      return
    }
    phase.value = 'generating'
    startTimers()
    await pollPlan()
  } catch (error) {
    errorMessage.value = describeStudyError(error)
  } finally {
    submitting.value = false
  }
}

function retryGenerate() {
  if (submitting.value) return
  handleSubmit()
}

function openPlan() {
  ElMessage.success('学习计划已生成')
  dialogVisible.value = false
}

/** 生成中允许先回列表：后台任务继续，列表里可看到“生成中” */
function runInBackground() {
  const planId = activePlanId.value
  stopTimers()
  dialogVisible.value = false
  ElMessage.info('已转入后台生成，可在列表中查看进度')
  contentRef.value?.reload(planId)
}

function handleDialogClosed() {
  const finishedId = activePlanId.value
  const showResult = phase.value === 'template'
  stopTimers()
  if (showResult && finishedId) contentRef.value?.reload(finishedId)
  if (phase.value !== 'generating') resetDialog()
}
</script>

<style scoped>
.studyplan__job-input {
  width: 100%;
}

.studyplan__error {
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.studyplan__hint {
  margin-top: var(--space-1);
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.studyplan__progress {
  padding: var(--space-3) 0 var(--space-1);
  text-align: center;
}

.studyplan__progress-icon {
  font-size: 28px;
  color: var(--color-primary);
}

.studyplan__progress-title {
  margin-top: var(--space-2);
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label-primary);
}

.studyplan__progress-meta {
  margin-top: var(--space-1);
  font-size: 13px;
  color: var(--color-label-secondary);
}

.studyplan__result {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-1) 0;
}
</style>
