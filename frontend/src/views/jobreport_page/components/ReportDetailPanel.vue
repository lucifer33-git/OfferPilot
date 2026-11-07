<template>
  <section class="report">
    <div class="report__reading">
      <SectionHeader
        title="报告详情"
        :description="headerDescription"
      >
        <template #actions>
          <el-button :loading="exporting" :disabled="!report" @click="handleExport">
            <FileDown :size="16" />
            导出 PDF
          </el-button>
        </template>
      </SectionHeader>

      <div v-if="loading" class="surface-card report__state">
        <el-skeleton :rows="6" animated />
      </div>

      <div v-else-if="error" class="surface-card report__state">
        <el-result icon="warning" title="报告加载失败" :sub-title="error">
          <template #extra>
            <el-button type="primary" @click="load(reportId)">重试</el-button>
          </template>
        </el-result>
      </div>

      <div v-else-if="!report" class="surface-card report__state">
        <EmptyState
          title="未找到该报告"
          description="可能为空态场景或报告已删除，可稍后重试。"
          :icon="FileText"
        />
      </div>

      <template v-else>
        <!-- 概览：分数、状态、关键词 -->
        <div class="surface-card report__overview">
          <div class="report__score">
            <span class="report__score-value">{{ report.score }}</span>
            <span class="report__score-label">匹配分</span>
          </div>
          <div class="report__overview-main">
            <p class="report__job">
              <span>{{ report.jobTitle }}</span>
              <TemplateBadge v-if="report.template?.isTemplate" />
            </p>
            <p class="report__meta">{{ [report.company, report.createdAt, report.status].filter(Boolean).join(' · ') }}</p>
            <div v-if="report.keywords.length" class="report__keywords">
              <span v-for="keyword in report.keywords" :key="keyword" class="report__keyword">
                {{ keyword }}
              </span>
            </div>
          </div>
        </div>

        <p v-if="report.error" class="report__error" role="alert">{{ report.error }}</p>

        <article v-for="section in report.sections" :key="section.title" class="surface-card report__section">
          <h3 class="text-title-3 report__section-title">{{ section.title }}</h3>
          <p class="report__section-content">{{ section.content }}</p>
        </article>
      </template>
    </div>
  </section>
</template>

<script setup>
/**
 * 求职报告 · 报告详情（§4.6 P-09）
 * -------------------------------------------------
 * 阅读列最大 760px：概览卡 + 分节内容 + 导出入口。
 * 报告数据来自 /api/job-reports/:id；覆盖 loading / error / empty / normal。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { FileDown, FileText } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import TemplateBadge from '@/components/common/TemplateBadge.vue'
import { describeExportError, exportReportPdf } from '@/api/reportExport'
import { getReportDetail } from '@/api/reports'
import { useAsyncData } from '@/composables/useAsyncData'
import { useAuthGuard } from '@/composables/useAuthGuard'

const props = defineProps({
  reportId: { type: String, default: 'report-001' },
})

const { data: report, loading, error, load } = useAsyncData((id) => getReportDetail(id), null)

const headerDescription = computed(() => {
  if (!report.value) return '阅读列最大 760px；报告数据来自后端 /reports。'
  return [report.value.jobTitle, report.value.company].filter(Boolean).join(' · ')
})

const { requireAuth } = useAuthGuard()
const exporting = ref(false)

/** 导出 PDF：需要登录；接口路径集中在 api/reportExport.js */
function handleExport() {
  if (!report.value || exporting.value) return
  requireAuth(async () => {
    exporting.value = true
    try {
      await exportReportPdf(report.value.id || props.reportId, { title: report.value.jobTitle })
      ElMessage.success('PDF 已开始下载')
    } catch (error) {
      ElMessage.error(describeExportError(error))
    } finally {
      exporting.value = false
    }
  })
}

onMounted(() => load(props.reportId))
watch(
  () => props.reportId,
  (id) => {
    if (id) load(id)
  },
)
</script>

<style scoped>
.report {
  display: flex;
  justify-content: center;
}

.report__reading {
  width: 100%;
  max-width: 760px;
}

.report__state {
  padding: var(--space-4);
}

.report__overview {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  margin-bottom: var(--space-3);
  padding: var(--space-4);
}

.report__score {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 88px;
  height: 88px;
  flex-shrink: 0;
  border-radius: 50%;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 8%, transparent);
}

.report__score-value {
  font-size: 30px;
  line-height: 36px;
  font-weight: 600;
}

.report__score-label {
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.report__overview-main {
  min-width: 0;
}

.report__job {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  font-size: 17px;
  font-weight: 600;
  color: var(--color-label);
}

.report__meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.report__keywords {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: var(--space-2);
}

.report__keyword {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.report__section {
  margin-bottom: var(--space-3);
  padding: var(--space-5);
}

.report__section-title {
  color: var(--color-label);
}

.report__section-content {
  margin-top: var(--space-2);
  font-size: 15px;
  line-height: 25px;
  color: var(--color-label-secondary);
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.report__error {
  margin-bottom: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-control);
  font-size: 13px;
  line-height: 20px;
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 8%, transparent);
}
</style>
