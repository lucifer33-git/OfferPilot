<template>
  <div class="page">
    <PageTitle
      title="求职报告"
      description="上传资料生成岗位匹配报告，并查看或导出结果；当前为本地样本数据，任务状态机待确认。"
    />

    <!-- 页内三视图：创建向导 / 任务列表 / 报告详情（§4.6 P-09） -->
    <el-segmented v-model="view" :options="VIEW_OPTIONS" />

    <WizardPanel v-if="view === '创建向导'" />
    <TasksPanel v-else-if="view === '任务列表'" @open-report="handleOpenReport" />
    <ReportDetailPanel v-else :report-id="activeReportId" />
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
import WizardPanel from './components/WizardPanel.vue'
import TasksPanel from './components/TasksPanel.vue'
import ReportDetailPanel from './components/ReportDetailPanel.vue'

const VIEW_OPTIONS = ['创建向导', '任务列表', '报告详情']

/** 默认展示任务列表，让访客直接看到 mock 报告数据 */
const view = ref('任务列表')
/** 当前查看的报告；点击列表时更新并切换到详情视图 */
const activeReportId = ref('report-001')

function handleOpenReport(id) {
  activeReportId.value = id
  view.value = '报告详情'
}
</script>
