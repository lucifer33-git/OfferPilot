<template>
  <section class="wizard">
    <div class="surface-card">
      <el-steps :active="activeStep" align-center>
        <el-step title="填写目标" description="目标岗位与关注维度" />
        <el-step title="生成报告" description="已提交，轮询生成状态" />
        <el-step title="查看报告" description="生成完成后自动打开详情" />
      </el-steps>
    </div>

    <div class="surface-card wizard__section">
      <SectionHeader
        title="生成报告"
        description="POST /api/v1/reports（202）→ 轮询 GET /reports/{id}；目标岗位为手动填写，岗位选择器待接入。"
      />

      <el-alert
        v-if="mockMode"
        class="wizard__alert"
        type="info"
        :closable="false"
        title="当前为 mock 模式，未提供报告创建接口"
        description="mock 下可在任务列表与报告详情查看样本；创建报告请使用真实模式（VITE_USE_MOCK=false）。"
      />

      <el-form label-position="top" @submit.prevent>
        <el-form-item label="目标岗位" required>
          <el-input
            v-model="targetTitle"
            placeholder="如：数据分析师（岗位选择器待接入）"
            :maxlength="32"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="关注维度">
          <el-checkbox-group v-model="focus">
            <el-checkbox v-for="option in REPORT_FOCUS_OPTIONS" :key="option.value" :value="option.value">
              {{ option.label }}
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>
      </el-form>

      <div v-if="statusText" class="wizard__progress" role="status">
        <span>{{ statusText }}</span>
        <span class="wizard__progress-time">已等待 {{ elapsed }} 秒</span>
      </div>

      <p v-if="errorMessage" class="wizard__error" role="alert">{{ errorMessage }}</p>

      <p class="wizard__hint">
        提示：每次生成会消耗额度；教育经历/项目经历为空时，后端可能返回「资料不完整」。
      </p>
    </div>

    <div class="wizard__footer">
      <span class="wizard__footer-hint">生成完成后自动打开报告详情</span>
      <div class="wizard__footer-actions">
        <el-button @click="$emit('open-report', activeReportId)" :disabled="!activeReportId">
          查看已生成报告
        </el-button>
        <el-button type="primary" :loading="submitting" :disabled="mockMode" @click="handleSubmit">
          生成报告
        </el-button>
      </div>
    </div>
  </section>
</template>

<script setup>
/**
 * 求职报告 · 创建向导（真实接口）
 * -------------------------------------------------
 * 契约：POST /reports（Header Idempotency-Key，202）→ 轮询 GET /reports/{id}。
 * 未提供岗位选择接口，目标岗位先手填标题（target_job_title ≤32）；
 * 文件上传与 PDF 导出后端未提供，不在此处伪造入口。
 */
import { computed, onBeforeUnmount, ref } from 'vue'

import SectionHeader from '@/components/common/SectionHeader.vue'
import { isMockMode } from '@/api/market'
import {
  REPORT_FOCUS_OPTIONS,
  createReport,
  describeReportError,
  getReportDetail,
} from '@/api/reports'

const emit = defineEmits(['open-report'])

const mockMode = isMockMode()
const targetTitle = ref('')
const focus = ref(['SKILL_GAP'])
const submitting = ref(false)
const statusText = ref('')
const elapsed = ref(0)
const errorMessage = ref('')
const activeReportId = ref('')
let alive = true

const activeStep = computed(() => {
  if (statusText.value === '已完成') return 3
  if (statusText.value) return 2
  return 1
})

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

function describeStatus(status) {
  return { QUEUED: '排队中', PROCESSING: '生成中', SUCCEEDED: '已完成', FAILED: '失败', TIMEOUT: '超时' }[status] || status
}

async function pollReport(reportId) {
  const startedAt = Date.now()
  const deadline = startedAt + 60000
  let failures = 0

  while (alive && Date.now() < deadline) {
    await sleep(1500)
    if (!alive) return
    elapsed.value = Math.round((Date.now() - startedAt) / 1000)

    try {
      const detail = await getReportDetail(reportId)
      failures = 0
      statusText.value = describeStatus(detail.rawStatus)

      if (detail.rawStatus === 'SUCCEEDED') {
        statusText.value = '已完成'
        activeReportId.value = reportId
        ElMessage.success('报告已生成')
        emit('open-report', reportId)
        return
      }
      if (detail.rawStatus === 'FAILED' || detail.rawStatus === 'TIMEOUT') {
        errorMessage.value = detail.error || '报告生成失败，请稍后重试'
        return
      }
    } catch (error) {
      failures += 1
      if (failures >= 3) {
        errorMessage.value = describeReportError(error)
        return
      }
    }
  }

  if (alive) errorMessage.value = '生成超时（60 秒），可稍后在任务列表确认结果'
}

async function handleSubmit() {
  if (submitting.value || mockMode) return
  errorMessage.value = ''
  statusText.value = ''
  elapsed.value = 0

  if (!targetTitle.value.trim()) {
    errorMessage.value = '请填写目标岗位'
    return
  }

  submitting.value = true
  try {
    const accepted = await createReport({
      target_job_title: targetTitle.value.trim(),
      focus: focus.value,
    })
    const reportId = accepted?.report_id
    if (!reportId) throw new Error('接口未返回 report_id，无法轮询')
    activeReportId.value = reportId
    statusText.value = '已提交'
    await pollReport(reportId)
  } catch (error) {
    errorMessage.value = describeReportError(error)
  } finally {
    submitting.value = false
  }
}

onBeforeUnmount(() => {
  alive = false
})
</script>

<style scoped>
.wizard {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.wizard__section {
  padding: var(--space-5);
}

.wizard__alert {
  margin-bottom: var(--space-3);
}

.wizard__progress {
  display: flex;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-control);
  font-size: 13px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.wizard__progress-time {
  color: var(--color-label-tertiary);
}

.wizard__error {
  margin-top: var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.wizard__hint {
  margin-top: var(--space-2);
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.wizard__footer {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  height: 64px;
  padding: 0 var(--space-4);
  border-radius: var(--radius-card);
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
  box-shadow: var(--shadow-1);
}

.wizard__footer-hint {
  font-size: 13px;
  color: var(--color-label-tertiary);
}

.wizard__footer-actions {
  display: flex;
  gap: var(--space-2);
}

@media (max-width: 767px) {
  .wizard__section {
    padding: var(--space-4);
  }

  .wizard__footer-hint {
    display: none;
  }

  .wizard__footer {
    justify-content: flex-end;
  }
}
</style>
