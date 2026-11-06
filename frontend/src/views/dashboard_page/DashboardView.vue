<template>
  <div class="page">
    <PageTitle
      title="数据仪表盘"
      description="只呈现岗位市场的聚合分布：岗位类型、技能需求与目标人群。不展示具体岗位、公司或投递入口。"
    />

    <!-- 指标卡：数值缺失不显示 0，薪资未采集只在指标卡出现一次 -->
    <DashboardMetrics :metrics="metrics" :loading="loading" />

    <div v-if="error" class="dashboard__state surface-card">
      <el-result icon="warning" title="数据源不可用" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <template v-else-if="!loading">
      <!-- 多维聚合分布：维度缺失或空数据时内部自行隐藏 -->
      <MarketBreakdowns :breakdowns="breakdowns" :market-meta="marketMeta" />

      <EmptyState
        v-if="isEmpty"
        class="surface-card dashboard__state"
        title="暂无统计数据"
        description="数据源已连接，但当前没有返回聚合指标；可稍后重试。"
      />

      <!-- 数据来源与口径：企业范围说明已收进来源条内联小字 -->
      <DataSourceBar
        :source="marketMeta"
        :salary-collected="metrics ? metrics.averageSalary != null : false"
      />
    </template>

    <!-- 技术前沿：独立只读接口，自带 loading / error / 空态，不依赖岗位聚合结果 -->
    <TechFrontierPanel />
  </div>
</template>

<script setup>
/**
 * 数据仪表盘
 * -------------------------------------------------
 * 产品定位为「学习 + 求职辅助」数据产品：岗位数据只用于计算聚合分布，
 * 页面不展示任何单条岗位、公司名、岗位列表或筛选态。
 * - 指标与分布来自 `GET /dashboard`（mock 模式由 fixtures 返回同结构数据）；
 * - 覆盖 loading / error / empty 三态，不含列表分页与关键词筛选。
 */
import { computed, onMounted } from 'vue'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import DashboardMetrics from './components/DashboardMetrics.vue'
import DataSourceBar from './components/DataSourceBar.vue'
import MarketBreakdowns from './components/MarketBreakdowns.vue'
import TechFrontierPanel from './components/TechFrontierPanel.vue'
import { getMarketOverview } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'

const { data, loading, error, load } = useAsyncData(getMarketOverview, null)

const metrics = computed(() => data.value?.metrics || null)
const marketMeta = computed(() => data.value?.marketMeta || null)
const breakdowns = computed(() => data.value?.breakdowns || {})

/** 指标与分布都没有时才展示空态；接口失败由 error 分支处理 */
const isEmpty = computed(
  () => !metrics.value && Object.keys(breakdowns.value).length === 0,
)

onMounted(load)
</script>

<style scoped>
.dashboard__state {
  padding: var(--space-4);
}
</style>
