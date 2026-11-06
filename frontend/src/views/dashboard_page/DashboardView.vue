<template>
  <div class="page">
    <PageTitle title="数据看板" description="岗位统计来自公开岗位样本；来源、样本量与口径见下方信息条。">
      <!-- TODO: RAG 检索与排序字段待产品确认 -->
    </PageTitle>

    <!-- 指标卡：数值缺失不显示 0，薪资缺失显示来源未公开 -->
    <DashboardMetrics :metrics="metrics" :loading="overviewLoading" />

    <!-- 搜索与分段筛选：真实模式下隐藏后端不支持的分类/标签 -->
    <section class="dashboard__toolbar">
      <div class="dashboard__search">
        <el-input v-model="filters.keyword" clearable placeholder="搜索岗位、技能或关键词">
          <template #prefix>
            <Search :size="18" class="dashboard__search-icon" />
          </template>
        </el-input>
      </div>

      <el-segmented v-if="mockMode" v-model="filters.category" :options="CATEGORY_OPTIONS" />

      <!-- 真实模式排序：薪资字段全为 null，不提供薪资排序；行业筛选同样不提供 -->
      <div v-if="!mockMode" class="dashboard__sort">
        <span class="dashboard__sort-label">排序</span>
        <el-select v-model="filters.sort" size="default" class="dashboard__sort-select">
          <el-option label="最新发布" value="-published_at" />
          <el-option label="缺口数量" value="gap_count" />
        </el-select>
      </div>
    </section>

    <!-- 排序口径说明：发布时间可能是采集时间回退值，不让用户误读排序结果 -->
    <p v-if="!mockMode" class="dashboard__sort-note">
      部分岗位发布时间为采集时间回退值，非真实发布日期。
    </p>

    <!-- 标签筛选：胶囊按钮，激活态用强调色（仅 mock 样本支持） -->
    <section v-if="mockMode" class="dashboard__tags" aria-label="标签筛选">
      <button
        v-for="tag in TAGS"
        :key="tag"
        type="button"
        class="dashboard__tag"
        :class="{ 'is-active': filters.tag === tag }"
        :aria-pressed="filters.tag === tag"
        @click="filters.tag = tag"
      >
        {{ tag }}
      </button>
    </section>

    <!-- 数据来源：字段缺失时显示待更新，不编造口径 -->
    <DataSourceBar :source="dataSource" />

    <!-- 多维分布：维度缺失或空数据时内部自行隐藏 -->
    <MarketBreakdowns
      v-if="!overviewLoading"
      :breakdowns="breakdowns"
      :market-meta="dataSource"
    />

    <!-- 列表区：loading / error / empty / normal 四态 -->
    <section class="dashboard__list surface-card">
      <SectionHeader
        title="数据列表"
        description="按筛选条件展示岗位 / 技能 / 热门记录，每条可进入详情。"
      />

      <div v-if="loading" class="dashboard__state">
        <el-skeleton :rows="6" animated />
      </div>

      <div v-else-if="error" class="dashboard__state">
        <el-result icon="warning" title="数据源不可用" :sub-title="error">
          <template #extra>
            <el-button type="primary" @click="reload">重试</el-button>
          </template>
        </el-result>
      </div>

      <div v-else-if="isEmpty" class="dashboard__state">
        <EmptyState :title="emptyTitle" :description="emptyDescription">
          <template v-if="hasActiveFilters && !sampleMissing" #action>
            <el-button @click="clearFilters">清除全部筛选</el-button>
          </template>
        </EmptyState>
      </div>

      <DashboardRecords
        v-else
        :records="records"
        :total="total"
        :page="filters.page"
        :page-size="pageSize"
        @page-change="handlePageChange"
      />
    </section>
  </div>
</template>

<script setup>
/**
 * 数据看板（规划文档 §4.6 P-03，模板 T2）
 * -------------------------------------------------
 * 大标题 → 指标卡 → 搜索 + 分段控件 + 标签筛选 → 列表与分页。
 * - 指标与来源条来自 `GET /dashboard`（真实岗位市场统计）；
 * - 列表 mock 模式走 fixtures，真实模式走 `GET /jobs`；
 * - 页面覆盖 loading / error / empty / normal 四态，接口失败显示「数据源不可用」。
 */
import { computed, onMounted, reactive, watch } from 'vue'
import { Search } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import DashboardMetrics from './components/DashboardMetrics.vue'
import DashboardRecords from './components/DashboardRecords.vue'
import DataSourceBar from './components/DataSourceBar.vue'
import MarketBreakdowns from './components/MarketBreakdowns.vue'
import { getDashboard, getMarketOverview } from '@/api/resources'
import { isMockMode } from '@/api/market'
import { useAsyncData } from '@/composables/useAsyncData'

const CATEGORY_OPTIONS = ['全部', '岗位', '技能', '热门']
const TAGS = ['全部', '数据', '行研', '金融科技', '产品', '算法', '后端']

/** 真实后端没有分类/标签字段，隐藏对应筛选，避免点了没反应 */
const mockMode = isMockMode()

/** 筛选与分页状态（参与请求） */
const filters = reactive({
  keyword: '',
  category: '全部',
  tag: '全部',
  sort: '-published_at',
  page: 1,
})
const pageSize = 5

const { data, loading: listLoading, error: listError, load: loadList } = useAsyncData(
  getDashboard,
  null,
)
const {
  data: overview,
  loading: overviewLoading,
  error: overviewError,
  load: loadOverview,
} = useAsyncData(getMarketOverview, null)

const loading = computed(() => listLoading.value || overviewLoading.value)
const error = computed(() => overviewError.value || listError.value)
const records = computed(() => data.value?.list || [])
const total = computed(() => data.value?.total || 0)
const metrics = computed(() => overview.value?.metrics || null)
const dataSource = computed(() => overview.value?.marketMeta || null)
const breakdowns = computed(() => overview.value?.breakdowns || {})
const isEmpty = computed(() => !loading.value && !error.value && total.value === 0)

/** 当前是否存在任何筛选条件（用于 0 结果时区分「筛选空」和「样本空」） */
const hasActiveFilters = computed(() => {
  if (filters.keyword.trim()) return true
  return mockMode && (filters.category !== '全部' || filters.tag !== '全部')
})

/**
 * 岗位样本尚未导入：真实模式下 `/jobs.total=0` 且统计口径的
 * `published_jobs=0`、同时没有任何筛选条件。
 * 与「筛选后 0 结果」是两种含义，不能显示同一个空态。
 */
const sampleMissing = computed(() => {
  if (mockMode || !isEmpty.value || hasActiveFilters.value) return false
  const published = metrics.value?.publishedJobs
  return published === null || published === 0
})

const emptyTitle = computed(() => {
  if (sampleMissing.value) return '岗位样本尚未导入'
  return hasActiveFilters.value ? '当前筛选下暂无记录' : '暂无数据记录'
})

const emptyDescription = computed(() => {
  if (sampleMissing.value) {
    return '后端 jobs 表暂无已发布岗位，与筛选条件无关；导入完成后会自动恢复。'
  }
  if (hasActiveFilters.value) {
    return '数据源已连接，可清除筛选或调整关键词后重试；这不代表库中没有岗位。'
  }
  return '数据源已连接，但当前没有可展示的记录。'
})

function params() {
  return {
    keyword: filters.keyword.trim(),
    category: filters.category,
    tag: filters.tag,
    sort: filters.sort,
    page: filters.page,
    pageSize,
  }
}

/** 错误重试：统计与列表一起重拉，避免只恢复一半 */
function reload() {
  loadOverview()
  loadList(params())
}

/** 筛选/分页只影响列表，不重复拉统计 */
function reloadList() {
  loadList(params())
}

function handlePageChange(page) {
  filters.page = page
  reloadList()
}

/** 筛选导致 0 结果时的一键恢复：清空关键词与分类/标签 */
function clearFilters() {
  filters.keyword = ''
  filters.category = '全部'
  filters.tag = '全部'
  filters.page = 1
  reloadList()
}

/** 关键词输入做 300ms 防抖，避免每次按键都请求 */
let keywordTimer
watch(
  () => filters.keyword,
  () => {
    clearTimeout(keywordTimer)
    keywordTimer = setTimeout(() => {
      filters.page = 1
      reloadList()
    }, 300)
  },
)

watch(
  () => [filters.category, filters.tag],
  () => {
    filters.page = 1
    reloadList()
  },
)

onMounted(reload)
</script>

<style scoped>
.dashboard__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.dashboard__search {
  flex: 1 1 320px;
  min-width: 0;
  max-width: 480px;
}

.dashboard__search-icon {
  color: var(--color-label-tertiary);
}

/* 真实模式排序：仅提供最新发布 / 缺口数量 */
.dashboard__sort {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.dashboard__sort-label {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.dashboard__sort-select {
  width: 132px;
}

/* 排序口径旁的小字提示，不使用弹窗 */
.dashboard__sort-note {
  margin: calc(-1 * var(--space-2)) 0 0 2px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.dashboard__tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

/* 胶囊筛选标签：未选中为浅填充，选中为 accent 10% 背景 */
.dashboard__tag {
  height: 32px;
  padding: 0 14px;
  border: none;
  border-radius: var(--radius-pill);
  font-size: 13px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
  cursor: pointer;
  transition:
    background-color var(--duration-fast) var(--ease-standard),
    color var(--duration-fast) var(--ease-standard);
}

.dashboard__tag:hover {
  background-color: var(--color-fill);
  color: var(--color-label);
}

.dashboard__tag.is-active {
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.dashboard__list {
  padding: var(--space-4);
}

.dashboard__state {
  padding: var(--space-3) 0;
}

@media (max-width: 767px) {
  .dashboard__search {
    max-width: none;
  }
}
</style>
