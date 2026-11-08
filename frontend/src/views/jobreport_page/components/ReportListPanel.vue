<template>
  <div class="report-list">
    <SectionHeader
      title="匹配报告"
      :description="`共 ${total} 份报告；点击任意一条进入报告详情。`"
    />

    <div v-if="loading" class="surface-card report-list__state">
      <el-skeleton :rows="5" animated />
    </div>

    <div v-else-if="error" class="surface-card report-list__state">
      <el-result icon="warning" title="报告加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="loadPage">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!reports.length" class="surface-card report-list__state">
      <EmptyState
        title="暂无匹配报告"
        description="当前为空态场景，可稍后重试查看样本报告。"
        :icon="ClipboardList"
      />
    </div>

    <template v-else>
      <ul class="report-list__items">
        <li v-for="report in reports" :key="report.id">
          <button
            type="button"
            class="surface-card report-list__item"
            @click="$emit('open-report', report.id)"
          >
            <span class="report-list__main">
              <span class="report-list__title">{{ report.jobTitle }}</span>
              <span class="report-list__meta">{{ [report.company, report.createdAt].filter(Boolean).join(' · ') }}</span>
              <span v-if="report.summary" class="report-list__summary">{{ report.summary }}</span>
            </span>
            <span class="report-list__side">
              <span class="report-list__score">{{ report.score === '—' ? '—' : `${report.score} 分` }}</span>
              <span class="report-list__status">{{ report.status }}</span>
            </span>
          </button>
        </li>
      </ul>

      <div class="report-list__pagination">
        <span class="report-list__count">共 {{ total }} 条</span>
        <el-pagination
          v-if="total > PAGE_SIZE"
          background
          layout="prev, pager, next"
          :current-page="page"
          :page-size="PAGE_SIZE"
          :total="total"
          @current-change="handlePageChange"
        />
      </div>
    </template>
  </div>
</template>

<script setup>
/**
 * 求职报告列表（分页 6 条/页，共 12 条 mock 数据）
 */
import { computed, onMounted, ref } from 'vue'
import { ClipboardList } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getReports } from '@/api/reports'
import { useAsyncData } from '@/composables/useAsyncData'

defineEmits(['open-report'])

const PAGE_SIZE = 6
const page = ref(1)
const { data, loading, error, load } = useAsyncData(getReports, null)

const reports = computed(() => data.value?.list || [])
const total = computed(() => data.value?.total || 0)

function loadPage() {
  load({ page: page.value, pageSize: PAGE_SIZE })
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadPage()
}

onMounted(loadPage)
</script>

<style scoped>
.report-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.report-list__state {
  padding: var(--space-3);
}

.report-list__items {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.report-list__item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  width: 100%;
  padding: var(--space-3);
  border: none;
  text-align: left;
  color: inherit;
  cursor: pointer;
}

.report-list__item:hover {
  background-color: var(--color-fill-secondary);
}

.report-list__main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.report-list__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.report-list__meta {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.report-list__summary {
  display: -webkit-box;
  margin-top: 4px;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 1;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.report-list__side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  flex-shrink: 0;
}

.report-list__score {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-accent);
}

.report-list__status {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.report-list__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-top: var(--space-3);
}

.report-list__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}
</style>
