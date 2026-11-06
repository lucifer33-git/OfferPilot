<template>
  <section class="frontier surface-card">
    <SectionHeader
      title="技术前沿"
      description="GitHub 公开仓库的近 30 天活跃快照；只展示聚合分布与代表仓库，不提供外链入口。"
    />

    <div v-if="loading" class="frontier__state">
      <el-skeleton :rows="4" animated />
    </div>

    <div v-else-if="error" class="frontier__state">
      <el-result icon="warning" title="技术前沿加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="loadPage">重试</el-button>
        </template>
      </el-result>
    </div>

    <template v-else-if="isEmpty">
      <EmptyState
        title="数据待更新"
        description="接口尚未返回技术前沿快照；这里不会展示推测条目，可稍后重试。"
      />
      <p v-if="sourceNote" class="frontier__note">{{ sourceNote }}</p>
    </template>

    <template v-else>
      <!-- 汇总：新增仓库数照实显示，0 时说明原因，不隐藏 -->
      <dl class="frontier__stats">
        <div class="frontier__stat">
          <dt>近 {{ data.windowDays }} 天新增上榜仓库</dt>
          <dd>{{ data.newRepos30d }}</dd>
          <p v-if="data.newRepos30d === 0" class="frontier__stat-note">近 30 天无新增上榜仓库</p>
        </div>
        <div class="frontier__stat">
          <dt>快照仓库数</dt>
          <dd>{{ data.sampleSize }}</dd>
          <p v-if="data.newReposSince" class="frontier__stat-note">统计起点 {{ data.newReposSince }}</p>
        </div>
        <div class="frontier__stat">
          <dt>刷新时间</dt>
          <dd class="frontier__stat-time">{{ refreshedText }}</dd>
        </div>
      </dl>

      <div class="frontier__grid">
        <div v-if="data.languages.length" class="frontier__group">
          <p class="frontier__group-title">语言 Top {{ data.languages.length }}</p>
          <ul class="frontier__bars">
            <li v-for="item in data.languages" :key="item.name" class="frontier__bar">
              <div class="frontier__bar-head">
                <span class="frontier__bar-name">{{ item.name }}</span>
                <span class="frontier__bar-value">{{ percent(item.ratio) }}</span>
              </div>
              <div class="frontier__track">
                <span class="frontier__fill" :style="{ width: barWidth(item) }" />
              </div>
            </li>
          </ul>
        </div>

        <div v-if="data.topics.length" class="frontier__group">
          <p class="frontier__group-title">Topic Top {{ data.topics.length }}</p>
          <ul class="frontier__bars">
            <li v-for="item in data.topics" :key="item.name" class="frontier__bar">
              <div class="frontier__bar-head">
                <span class="frontier__bar-name">{{ item.name }}</span>
                <span class="frontier__bar-value">{{ percent(item.ratio) }}</span>
              </div>
              <div class="frontier__track">
                <span class="frontier__fill" :style="{ width: barWidth(item) }" />
              </div>
            </li>
          </ul>
          <p class="frontier__group-note">一个仓库可含多个 topic，占比之和可能超过 100%。</p>
        </div>
      </div>

      <!-- 代表仓库：接口只给名称/语言/star/简介，刻意没有 URL，这里不做跳转 -->
      <div v-if="data.items.length" class="frontier__repos">
        <p class="frontier__group-title">代表仓库</p>
        <ul class="frontier__repo-list">
          <li v-for="item in data.items" :key="item.repoName" class="frontier__repo">
            <div class="frontier__repo-head">
              <span class="frontier__repo-name">{{ item.repoName }}</span>
              <span v-if="item.language" class="frontier__repo-lang">{{ item.language }}</span>
              <span class="frontier__repo-stars">{{ stars(item.stars) }} star</span>
            </div>
            <p class="frontier__repo-desc">{{ item.description || '简介未提供' }}</p>
          </li>
        </ul>

        <el-pagination
          v-if="data.total > data.pageSize"
          class="frontier__pagination"
          background
          layout="prev, pager, next"
          :current-page="page"
          :page-size="data.pageSize"
          :total="data.total"
          @current-change="handlePageChange"
        />
      </div>

      <p v-if="sourceNote" class="frontier__note">{{ sourceNote }}</p>
    </template>
  </section>
</template>

<script setup>
/**
 * 技术前沿模块（`GET /api/v1/dashboard/tech-frontier`）
 * -------------------------------------------------
 * 契约见 backend/docs/api/30-tech-frontier.md：
 * - 展示语言 Top N、topic Top N、近 30 天新增仓库数与代表仓库（默认 6 条/页）；
 * - 条目刻意不返回 URL，本组件也不渲染任何外链；
 * - `refreshed_at=null` 或 `source=none` → 「数据待更新」，不编造条目；
 * - `new_repos_30d=0` 照实显示 0，并说明「近 30 天无新增上榜仓库」；
 * - `source_note` 原样展示。
 */
import { computed, onMounted, ref } from 'vue'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getTechFrontier, isEmptyFrontier } from '@/api/techFrontier'
import { useAsyncData } from '@/composables/useAsyncData'

const PAGE_SIZE = 6
const TOP_N = 10
const page = ref(1)

const { data, loading, error, load } = useAsyncData(getTechFrontier, null)

const isEmpty = computed(() => isEmptyFrontier(data.value))
const sourceNote = computed(() => data.value?.sourceNote || '')

const refreshedText = computed(() => {
  const value = data.value?.refreshedAt
  if (!value) return '待更新'
  return String(value).replace('T', ' ').slice(0, 16)
})

function loadPage() {
  load({ page: page.value, pageSize: PAGE_SIZE, topN: TOP_N })
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadPage()
}

/** 占比以接口 ratio 为准；缺失时按 repo_count / sample_size 兜底，并标注未提供 */
function percent(ratio) {
  if (typeof ratio !== 'number') return '占比未提供'
  return `${(ratio * 100).toFixed(1)}%`
}

function barWidth(item) {
  const ratio = typeof item.ratio === 'number' ? item.ratio : item.repoCount / (data.value?.sampleSize || 1)
  return `${Math.min(Math.max(ratio * 100, 1), 100)}%`
}

function stars(value) {
  return Number(value || 0).toLocaleString('zh-CN')
}

onMounted(loadPage)
</script>

<style scoped>
.frontier {
  padding: var(--space-4);
}

.frontier__state {
  margin-top: var(--space-3);
}

.frontier__stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-3);
  margin: var(--space-4) 0 0;
}

.frontier__stat {
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.frontier__stat dt {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.frontier__stat dd {
  margin: 4px 0 0;
  font-size: 24px;
  line-height: 30px;
  font-weight: 600;
  color: var(--color-label);
}

.frontier__stat-time {
  font-size: 14px !important;
  line-height: 20px !important;
  font-weight: 500 !important;
}

.frontier__stat-note {
  margin-top: 2px;
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.frontier__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-4);
  margin-top: var(--space-4);
}

.frontier__group-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label-secondary);
}

.frontier__bars {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: var(--space-3) 0 0;
  padding: 0;
  list-style: none;
}

.frontier__bar-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
  margin-bottom: 4px;
}

.frontier__bar-name {
  font-size: 12px;
  color: var(--color-label);
  overflow-wrap: anywhere;
}

.frontier__bar-value {
  font-size: 11px;
  color: var(--color-label-tertiary);
  white-space: nowrap;
}

.frontier__track {
  height: 6px;
  border-radius: var(--radius-pill);
  background-color: var(--color-fill);
  overflow: hidden;
}

.frontier__fill {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background-color: var(--color-accent);
}

.frontier__group-note {
  margin-top: var(--space-2);
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.frontier__repos {
  margin-top: var(--space-5);
}

.frontier__repo-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: var(--space-3) 0 0;
  padding: 0;
  list-style: none;
}

.frontier__repo {
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.frontier__repo-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.frontier__repo-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
  overflow-wrap: anywhere;
}

.frontier__repo-lang {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill);
}

.frontier__repo-stars {
  margin-left: auto;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.frontier__repo-desc {
  margin-top: 4px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-secondary);
  overflow-wrap: anywhere;
}

.frontier__pagination {
  display: flex;
  justify-content: center;
  margin-top: var(--space-3);
}

.frontier__note {
  margin-top: var(--space-3);
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .frontier__stats,
  .frontier__grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
