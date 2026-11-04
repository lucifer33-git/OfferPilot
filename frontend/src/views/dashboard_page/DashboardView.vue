<template>
  <div class="page">
    <PageTitle title="数据看板" description="查找岗位、技能与热门数据；数据来自本地样本，支持搜索、筛选与分页。">
      <!-- TODO: RAG 检索与排序字段待产品确认 -->
    </PageTitle>

    <!-- 搜索与分段筛选 -->
    <section class="dashboard__toolbar">
      <div class="dashboard__search">
        <!-- TODO(api): 搜索请求与 RAG 检索未接入；当前仅保留输入框结构 -->
        <el-input v-model="filters.keyword" clearable placeholder="搜索岗位、技能或关键词">
          <template #prefix>
            <Search :size="18" class="dashboard__search-icon" />
          </template>
        </el-input>
      </div>

      <el-segmented v-model="filters.category" :options="CATEGORY_OPTIONS" />
    </section>

    <!-- 标签筛选：胶囊按钮，激活态用强调色 -->
    <section class="dashboard__tags" aria-label="标签筛选">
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
        <el-result icon="warning" title="数据加载失败" :sub-title="error">
          <template #extra>
            <el-button type="primary" @click="reload">重试</el-button>
          </template>
        </el-result>
      </div>

      <div v-else-if="isEmpty" class="dashboard__state">
        <EmptyState
          title="当前筛选下暂无记录"
          description="可以调整筛选条件或稍后重试查看样本数据。"
        />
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
 * 大标题 → 搜索 + 分段控件 + 标签筛选 → 列表与分页。
 * 数据来自 DEV mock；页面覆盖 loading / error / empty / normal 四态。
 */
import { computed, onMounted, reactive, watch } from 'vue'
import { Search } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import DashboardRecords from './components/DashboardRecords.vue'
import DataSourceBar from './components/DataSourceBar.vue'
import { getDashboard } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'

const CATEGORY_OPTIONS = ['全部', '岗位', '技能', '热门']
const TAGS = ['全部', '数据', '行研', '金融科技', '产品', '算法', '后端']

/** 筛选与分页状态（参与请求） */
const filters = reactive({
  keyword: '',
  category: '全部',
  tag: '全部',
  page: 1,
})
const pageSize = 5

const { data, loading, error, load } = useAsyncData(getDashboard, null)

const records = computed(() => data.value?.list || [])
const total = computed(() => data.value?.total || 0)
const dataSource = computed(() => data.value?.source || null)
const isEmpty = computed(() => !loading.value && !error.value && total.value === 0)

function reload() {
  load({
    keyword: filters.keyword.trim(),
    category: filters.category,
    tag: filters.tag,
    page: filters.page,
    pageSize,
  })
}

function handlePageChange(page) {
  filters.page = page
  reload()
}

/** 关键词输入做 300ms 防抖，避免每次按键都请求 */
let keywordTimer
watch(
  () => filters.keyword,
  () => {
    clearTimeout(keywordTimer)
    keywordTimer = setTimeout(() => {
      filters.page = 1
      reload()
    }, 300)
  },
)

watch(
  () => [filters.category, filters.tag],
  () => {
    filters.page = 1
    reload()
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
