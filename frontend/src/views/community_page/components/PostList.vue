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

    <div v-else-if="!allPosts.length" class="surface-card post-list__state">
      <EmptyState
        title="还没有帖子"
        description="当前还没有已发布内容，可以发布第一篇帖子。"
        :icon="MessagesSquare"
      />
    </div>

    <template v-else>
      <ul class="post-list__items">
        <li v-for="post in allPosts" :key="post.id">
          <component
            :is="post.status === 'PENDING' ? 'article' : RouterLink"
            class="surface-card post-list__item"
            :to="post.status === 'PENDING' ? undefined : { name: 'community-post-detail', params: { id: post.id } }"
          >
            <div class="post-list__author">
              <span class="post-list__avatar">{{ post.author.avatarText }}</span>
              <div class="post-list__author-info">
                <span class="post-list__name">{{ post.author.name }}</span>
                <span class="post-list__school">{{ post.author.school }}</span>
              </div>
              <!-- 自己刚提交、审核结论为 flag 的帖子：列表可见但标记待审核 -->
              <span v-if="post.status === 'PENDING'" class="post-list__badge">待审核</span>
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
          </component>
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
 * 列表来自 `GET /community/posts`（api/community.js 已适配 camelCase + data.list）；
 * 待审核的自己的帖子由父组件传入并前置展示，接口列表本身只返回 PUBLISHED。
 * loading / error / empty / normal 四态由本组件维护。
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { MessagesSquare } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import { listPosts } from '@/api/community'
import { useAsyncData } from '@/composables/useAsyncData'

const props = defineProps({
  pendingPosts: { type: Array, default: () => [] },
})

const PAGE_SIZE = 5
const page = ref(1)

const { data, loading, error, load } = useAsyncData(listPosts, null)
const posts = computed(() => data.value?.list || [])
const total = computed(() => data.value?.total || 0)

/** 待审帖本地前置；按 id 去重，避免与接口返回重复 */
const allPosts = computed(() => {
  const seen = new Set()
  return [...props.pendingPosts, ...posts.value].filter((post) => {
    if (seen.has(post.id)) return false
    seen.add(post.id)
    return true
  })
})

function loadPage() {
  load({ page: page.value, pageSize: PAGE_SIZE })
}

function handlePageChange(nextPage) {
  page.value = nextPage
  loadPage()
}

onMounted(loadPage)

defineExpose({ refresh: loadPage })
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

/* 待审核状态：弱化但不隐藏，让作者知道自己帖子的处理进度 */
.post-list__badge {
  margin-left: auto;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-warning, #b25e00);
  background-color: color-mix(in srgb, currentColor 12%, transparent);
}

.post-list__badge + .post-list__time {
  margin-left: var(--space-2);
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
  margin-top: var(--space-3);
}

.post-list__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}
</style>
