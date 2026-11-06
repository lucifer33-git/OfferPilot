<template>
  <div class="page">
    <PageTitle
      title="求职报告"
      description="按目标岗位生成匹配报告；真实模式走 /api/v1/reports，mock 模式展示样本数据。"
    />

    <!-- 页内三视图：创建向导 / 任务列表 / 报告详情（§4.6 P-09） -->
    <el-segmented v-model="view" :options="VIEW_OPTIONS" />

    <WizardPanel v-if="view === '创建向导'" @open-report="handleOpenReport" />
    <TasksPanel v-else-if="view === '任务列表'" @open-report="handleOpenReport" />
    <ReportDetailPanel v-else-if="activeReportId" :report-id="activeReportId" />
    <div v-else class="surface-card page__empty">
      <el-empty description="请先在「任务列表」选择一份报告" />
    </div>
  </div>
</template>

<script setup>
/**
 * 求职报告（规划文档 §4.6 P-09）
 * -------------------------------------------------
 * 按规划，多步骤流程属于"页内视图状态"，不拆成子路由；
 * 三个视图各自独立成组件，避免单文件膨胀。
 */
import { ref } from 'vue'

import PageTitle from '@/components/common/PageTitle.vue'
import { isMockMode } from '@/api/market'
import WizardPanel from './components/WizardPanel.vue'
import TasksPanel from './components/TasksPanel.vue'
import ReportDetailPanel from './components/ReportDetailPanel.vue'

const VIEW_OPTIONS = ['创建向导', '任务列表', '报告详情']

/** 默认展示任务列表，让用户先看到已有报告 */
const view = ref('任务列表')
/** mock 模式有固定样本 id；真实模式必须先选报告，避免请求不存在的详情 */
const activeReportId = ref(isMockMode() ? 'report-001' : '')

function handleOpenReport(id) {
  activeReportId.value = id
  view.value = '报告详情'
}
</script>

<style scoped>
.page__empty {
  padding: var(--space-4);
}
</style>
