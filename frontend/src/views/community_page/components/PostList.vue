<template>
  <div class="post-list">
    <div v-if="loading" class="surface-card post-list__state">
      <el-skeleton :rows="5" animated />
    </div>

    <div v-else-if="error" class="surface-card post-list__state">
      <el-result icon="warning" title="帖子加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!posts.length" class="surface-card post-list__state">
      <EmptyState
        title="还没有帖子"
        description="当前为空态场景，可稍后重试查看样本帖子。"
        :icon="MessagesSquare"
      />
    </div>

    <template v-else>
      <ul class="post-list__items">
        <li v-for="post in posts" :key="post.id">
          <RouterLink
            class="surface-card post-list__item"
            :to="{ name: 'community-post-detail', params: { id: post.id } }"
          >
            <div class="post-list__author">
              <span class="post-list__avatar">{{ post.author.avatarText }}</span>
              <div class="post-list__author-info">
                <span class="post-list__name">{{ post.author.name }}</span>
                <span class="post-list__school">{{ post.author.school }}</span>
              </div>
              <span class="post-list__time">{{ post.createdAt }}</span>
            </div>

            <p class="post-list__title">{{ post.title }}</p>
            <p class="post-list__summary">{{ post.summary }}</p>

            <div class="post-list__foot">
              <span class="post-list__tags">
                <span v-for="tag in post.tags" :key="tag" class="post-list__tag">{{ tag }}</span>
              </span>
              <span class="post-list__stats">
                <span>{{ post.repliesCount }} 回复</span>
                <span>{{ post.likes }} 赞</span>
              </span>
            </div>
          </RouterLink>
        </li>
      </ul>

      <div class="post-list__pagination">
        <span class="post-list__count">共 {{ total }} 条</span>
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
 * 社区帖子列表
 * -------------------------------------------------
 * 数据来自 /api/community/posts，分页展示摘要；
 * loading / error / empty / normal 四态由本组件维护。
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { MessagesSquare } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import { getPosts } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'

const PAGE_SIZE = 5
const page = ref(1)

const { data, loading, error, load } = useAsyncData(getPosts, null)
const posts = computed(() => data.value?.list || [])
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
.post-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.post-list__state {
  padding: var(--space-3);
}

.post-list__items {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.post-list__item {
  display: block;
  padding: var(--space-4);
  color: inherit;
}

.post-list__author {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.post-list__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
  background-color: var(--color-fill);
}

.post-list__author-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.post-list__name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.post-list__school {
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.post-list__time {
  margin-left: auto;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.post-list__title {
  margin-top: var(--space-3);
  font-size: 17px;
  font-weight: 600;
  line-height: 26px;
  color: var(--color-label);
}

.post-list__summary {
  display: -webkit-box;
  margin-top: 4px;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  font-size: 13px;
  line-height: 21px;
  color: var(--color-label-secondary);
}

.post-list__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-3);
}

.post-list__tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
}

.post-list__tag {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 8%, transparent);
}

.post-list__stats {
  display: inline-flex;
  gap: var(--space-3);
  margin-left: auto;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.post-list__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding-top: var(--space-3);
  border-top: 1px solid var(--color-separator);
}

.post-list__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}
</style>
