<template>
  <section class="resource-list">
    <SectionHeader
      title="学习资源"
      :description="`共 ${total} 份资源，覆盖计算机类、金融/财会类与英语语法、高等数学、线性代数、概率论与数理统计；可按分类、标签或关键词筛选。`"
    >
      <template #actions>
        <el-button v-if="isAdmin" size="small" @click="importVisible = true">
          <Link2 :size="16" class="resource-list__action-icon" />
          从链接导入
        </el-button>
      </template>
    </SectionHeader>

    <div class="resource-list__filters">
      <el-input
        v-model="keyword"
        clearable
        placeholder="搜索标题、标签或摘要"
        class="resource-list__keyword"
      >
        <template #prefix>
          <Search :size="18" class="resource-list__search-icon" />
        </template>
      </el-input>
      <el-select v-model="category" clearable placeholder="全部分类" class="resource-list__select">
        <el-option
          v-for="item in RESOURCE_CATEGORIES"
          :key="item.value"
          :label="item.label"
          :value="item.value"
        />
      </el-select>
      <el-select
        v-model="tag"
        clearable
        filterable
        placeholder="全部标签"
        class="resource-list__select"
        :disabled="!tagOptions.length"
      >
        <el-option v-for="item in tagOptions" :key="item.value" :label="item.label" :value="item.value" />
      </el-select>
    </div>

    <div v-if="loading" class="surface-card resource-list__state">
      <el-skeleton :rows="4" animated />
    </div>

    <div v-else-if="error" class="surface-card resource-list__state">
      <el-result icon="warning" title="资源加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="loadResources">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!resources.length" class="surface-card resource-list__state">
      <EmptyState
        :title="hasFilters ? '没有符合筛选条件的资源' : '暂无学习资源'"
        :description="emptyDescription"
        :icon="BookOpen"
      >
        <template v-if="hasFilters" #action>
          <el-button size="small" @click="resetFilters">清空筛选</el-button>
        </template>
      </EmptyState>
    </div>

    <template v-else>
      <ul class="resource-list__items">
        <li v-for="item in resources" :key="item.id">
          <button type="button" class="surface-card resource-list__item" @click="openDetail(item.id)">
            <div class="resource-list__badges">
              <span class="resource-list__category">{{ item.category }}</span>
              <span v-if="item.isExternal" class="resource-list__external">
                <Globe2 :size="12" />
                来自外部链接
              </span>
            </div>
            <p class="resource-list__title">{{ item.title }}</p>
            <p v-if="item.summary" class="resource-list__summary">{{ item.summary }}</p>
            <p class="resource-list__meta">{{ resourceMeta(item) }}</p>
            <p v-if="item.isExternal && item.sourceDomain" class="resource-list__source">
              来源：{{ item.sourceDomain }}
            </p>
            <span v-if="item.tags.length" class="resource-list__tags">
              <span v-for="tagItem in item.tags.slice(0, 5)" :key="tagItem" class="resource-list__tag">
                {{ tagItem }}
              </span>
            </span>
          </button>
        </li>
      </ul>

      <div class="resource-list__pagination">
        <span class="resource-list__count">共 {{ total }} 条</span>
        <el-pagination
          v-if="total > PAGE_SIZE"
          background
          layout="prev, pager, next"
          :current-page="page"
          :page-size="PAGE_SIZE"
          :total="total"
          @current-change="handlePage"
        />
      </div>
    </template>

    <StudyResourceDetailDrawer v-model="detailVisible" :resource-id="selectedResourceId" />

    <ResourceImportDialog
      v-model="importVisible"
      @imported="handleImported"
    />
  </section>
</template>

<script setup>
/**
 * 学习规划 · 资源区
 * -------------------------------------------------
 * - 资源列表走 GET /learning/resources（分类/标签/关键词 + 分页）；
 * - 点击卡片拉取详情并在抽屉中用 MarkdownView 渲染正文；
 * - 「从链接导入」处理成功与四类失败原因；
 * - 分类保留两个求职方向与四个公共课方向。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { BookOpen, Globe2, Link2, Search } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { RESOURCE_CATEGORIES, listResources } from '@/api/learningResources'
import { useAdminAccess } from '@/composables/useAdminAccess'
import { useAsyncData } from '@/composables/useAsyncData'
import ResourceImportDialog from './ResourceImportDialog.vue'
import StudyResourceDetailDrawer from './StudyResourceDetailDrawer.vue'

const PAGE_SIZE = 6

const keyword = ref('')
const category = ref('')
const tag = ref('')
const page = ref(1)
const detailVisible = ref(false)
const importVisible = ref(false)
const selectedResourceId = ref('')

// 「从链接导入」仅管理员可用：入口按 /users/me 的 role 判定，未确认前不显示
const { isAdmin, checkAdminAccess } = useAdminAccess()

const { data, loading, error, load } = useAsyncData((params) => listResources(params), null)
const resources = computed(() => data.value?.items || [])
const total = computed(() => data.value?.total || 0)
const tagOptions = computed(() => data.value?.tagOptions || [])
const hasFilters = computed(
  () => Boolean(keyword.value.trim() || category.value || tag.value),
)
const emptyDescription = computed(() => {
  if (hasFilters.value) return '试试其他关键词、分类或标签，或清空筛选后查看全部资源。'
  return isAdmin.value
    ? '可以点击「从链接导入」添加公开网页，或等待管理员发布站内文档。'
    : '可以等待管理员发布站内文档。'
})

function resourceMeta(item) {
  return [
    item.levelLabel,
    item.durationMinutes ? `约 ${item.durationMinutes} 分钟` : '',
    item.audience,
  ]
    .filter(Boolean)
    .join(' · ')
}

function loadResources() {
  load({
    page: page.value,
    pageSize: PAGE_SIZE,
    category: category.value,
    tag: tag.value,
    keyword: keyword.value.trim(),
  })
}

function handlePage(next) {
  page.value = next
  loadResources()
}

function resetFilters() {
  keyword.value = ''
  category.value = ''
  tag.value = ''
  page.value = 1
  loadResources()
}

function openDetail(id) {
  selectedResourceId.value = id
  detailVisible.value = true
}

function handleImported() {
  // 导入结果是「待整理」草稿，前台列表不会出现，刷新即可
  page.value = 1
  loadResources()
}

let keywordTimer
watch(keyword, () => {
  clearTimeout(keywordTimer)
  keywordTimer = setTimeout(() => {
    page.value = 1
    loadResources()
  }, 300)
})

watch([category, tag], () => {
  page.value = 1
  loadResources()
})

onMounted(() => {
  checkAdminAccess()
  loadResources()
})
</script>

<style scoped>
.resource-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.resource-list__state {
  padding: var(--space-3);
}

.resource-list__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.resource-list__keyword {
  flex: 1 1 300px;
  max-width: 440px;
}

.resource-list__select {
  width: 168px;
}

.resource-list__action-icon {
  margin-right: 4px;
}

.resource-list__search-icon {
  color: var(--color-label-tertiary);
}

.resource-list__items {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.resource-list__item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  padding: var(--space-3);
  border: 1px solid var(--color-separator);
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.resource-list__item:hover {
  border-color: var(--color-accent);
  box-shadow: var(--shadow-1);
}

.resource-list__badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.resource-list__category {
  width: fit-content;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.resource-list__external {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.resource-list__title {
  font-size: 15px;
  font-weight: 600;
  line-height: 22px;
  color: var(--color-label);
}

.resource-list__summary {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.resource-list__meta {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.resource-list__source {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.resource-list__tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 2px;
}

.resource-list__tag {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.resource-list__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-top: var(--space-3);
}

.resource-list__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .resource-list__items {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 767px) {
  .resource-list__select {
    width: 100%;
  }
}
</style>
