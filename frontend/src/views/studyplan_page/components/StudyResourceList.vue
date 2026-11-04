<template>
  <!-- 学习资源 -->
  <section class="resource-list">
    <SectionHeader title="学习资源" description="共 {{ total }} 份资源，可按类型与关键词筛选。" />

    <div class="resource-list__filters">
      <el-input v-model="keyword" clearable placeholder="搜索课程、技能或岗位">
        <template #prefix>
          <Search :size="18" class="resource-list__search-icon" />
        </template>
      </el-input>
      <el-segmented v-model="resourceType" :options="RESOURCE_TYPES" />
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
        title="暂无学习资源"
        description="可以调整筛选条件或稍后重试查看样本资源。"
        :icon="BookOpen"
      />
    </div>

    <template v-else>
      <ul class="resource-list__items">
        <li v-for="item in resources" :key="item.id">
          <RouterLink
            class="surface-card resource-list__item"
            :to="{ name: 'study-plan-detail', params: { id: item.id } }"
          >
            <span class="resource-list__type">{{ item.type }}</span>
            <p class="resource-list__title">{{ item.title }}</p>
            <p class="resource-list__meta">
              {{ item.provider }} · {{ item.duration }} · {{ item.level }}
            </p>
            <p class="resource-list__summary">{{ item.summary }}</p>
            <span class="resource-list__tags">
              <span v-for="tag in item.tags" :key="tag" class="resource-list__tag">{{ tag }}</span>
            </span>
          </RouterLink>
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
  </section>
</template>

<script setup>
/**
 * 学习规划 · 资源列表
 * -------------------------------------------------
 * 类型/关键词筛选 + 分页；维护独立的 loading / error / empty 状态。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { BookOpen, Search } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getStudyResources } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'

const RESOURCE_TYPES = ['全部', '课程', '技能', '岗位']
const PAGE_SIZE = 6

const keyword = ref('')
const resourceType = ref('全部')
const page = ref(1)

const { data, loading, error, load } = useAsyncData((params) => getStudyResources(params), null)
const resources = computed(() => data.value?.list || [])
const total = computed(() => data.value?.total || 0)

function loadResources() {
  load({
    page: page.value,
    pageSize: PAGE_SIZE,
    type: resourceType.value,
    keyword: keyword.value.trim(),
  })
}

function handlePage(next) {
  page.value = next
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

watch(resourceType, () => {
  page.value = 1
  loadResources()
})

onMounted(loadResources)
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
  gap: var(--space-3);
}

.resource-list__filters :deep(.el-input) {
  flex: 1 1 320px;
  max-width: 480px;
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
  padding: var(--space-3);
  color: inherit;
}

.resource-list__type {
  width: fit-content;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.resource-list__title {
  font-size: 15px;
  font-weight: 600;
  line-height: 22px;
  color: var(--color-label);
}

.resource-list__meta {
  font-size: 12px;
  color: var(--color-label-tertiary);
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

.resource-list__tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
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
  padding-top: var(--space-2);
  border-top: 1px solid var(--color-separator);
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
</style>
