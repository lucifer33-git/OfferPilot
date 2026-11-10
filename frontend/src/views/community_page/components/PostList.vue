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
          <component :is="post.status === 'PENDING' ? 'article' : 'div'" class="surface-card post-list__item">
            <!-- 整卡可点的覆盖式链接；点赞按钮是它的兄弟节点，避免 <a> 内嵌按钮 -->
            <RouterLink
              v-if="post.status === 'PUBLISHED'"
              class="post-list__overlay"
              :to="{ name: 'community-post-detail', params: { id: post.id } }"
              :aria-label="`查看帖子：${post.title}`"
            />
            <div class="post-list__author">
              <span class="post-list__avatar">{{ post.author.avatarText }}</span>
              <div class="post-list__author-info">
                <span class="post-list__name">{{ post.author.name }}</span>
                <span class="post-list__school">{{ post.author.school }}</span>
              </div>
              <!-- 自己提交后进入审核 / 被处置的内容：保留条目并说明处理进度 -->
              <span
                v-if="post.status !== 'PUBLISHED'"
                class="post-list__badge"
                :class="`post-list__badge--${post.status.toLowerCase()}`"
              >
                {{ statusLabel(post) }}
              </span>
              <span class="post-list__time">{{ post.createdAt }}</span>
            </div>

            <p class="post-list__title">{{ post.title }}</p>
            <p class="post-list__summary">{{ post.summary }}</p>
            <p
              v-if="post.status !== 'PUBLISHED'"
              class="post-list__review"
              :class="`post-list__review--${post.status.toLowerCase()}`"
            >
              {{ statusDetail(post) }}
            </p>

            <div class="post-list__foot">
              <span class="post-list__tags">
                <span v-for="tag in post.tags" :key="tag" class="post-list__tag">{{ tag }}</span>
              </span>
              <span class="post-list__stats">
                <span>{{ post.repliesCount }} 回复</span>
                <button
                  v-if="post.status === 'PUBLISHED'"
                  type="button"
                  class="post-list__like"
                  :class="{ 'is-liked': post.likedByMe }"
                  :aria-pressed="post.likedByMe"
                  :aria-label="post.likedByMe ? '取消点赞' : '点赞'"
                  :disabled="likingId === post.id"
                  @click.prevent.stop="toggleLike(post)"
                >
                  <Heart
                    :size="14"
                    :stroke-width="2"
                    :fill="post.likedByMe ? 'currentColor' : 'none'"
                  />
                  <span>{{ post.likes }}</span>
                </button>
                <span v-else>{{ post.likes }} 赞</span>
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
 * 按后端新逻辑，接口会在已发布内容中额外返回当前用户自己的待审帖（PENDING），
 * 其他人的待审内容不会出现；本组件只负责渲染状态与禁用待审帖的详情入口。
 * loading / error / empty / normal 四态由本组件维护。
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { Heart, MessagesSquare } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import {
  describeCommunityError,
  describeReviewState,
  likePost,
  listPosts,
  unlikePost,
} from '@/api/community'
import { useAsyncData } from '@/composables/useAsyncData'
import { useAuthGuard } from '@/composables/useAuthGuard'

const PAGE_SIZE = 5
const page = ref(1)
const likingId = ref('')
const { requireAuth } = useAuthGuard()

const { data, loading, error, load } = useAsyncData(listPosts, null)
const posts = computed(() => data.value?.list || [])
const total = computed(() => data.value?.total || 0)
const allPosts = computed(() => posts.value)

/**
 * 点赞 / 取消点赞：先乐观更新，再用接口返回值校准；
 * 失败回滚到点击前的状态，并提示可读原因。
 */
async function toggleLike(post) {
  if (post.status !== 'PUBLISHED' || likingId.value === post.id) return
  if (!requireAuth()) return

  const nextLiked = !post.likedByMe
  const previousLikes = post.likes
  likingId.value = post.id
  post.likedByMe = nextLiked
  post.likes = Math.max(0, previousLikes + (nextLiked ? 1 : -1))

  try {
    const result = nextLiked ? await likePost(post.id) : await unlikePost(post.id)
    post.likedByMe = result.liked
    post.likes = result.likes
  } catch (err) {
    post.likedByMe = !nextLiked
    post.likes = previousLikes
    ElMessage.error(describeCommunityError(err, '点赞'))
  } finally {
    likingId.value = ''
  }
}

/** 作者可见的状态：PENDING=审核中，REMOVED 再按 review.action 区分驳回/隐藏 */
function statusLabel(post) {
  return describeReviewState(post).label
}

/** 待审说明原因，已处置说明结果 + 理由 + 时间 */
function statusDetail(post) {
  return describeReviewState(post).detail
}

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
  position: relative;
  display: block;
  padding: var(--space-4);
  color: inherit;
}

/* 覆盖式链接：让整张卡片可点，同时把交互元素（点赞按钮）留在链接之外 */
.post-list__overlay {
  position: absolute;
  inset: 0;
  z-index: 0;
  border-radius: inherit;
}

.post-list__overlay:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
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

.post-list__badge--removed {
  color: var(--color-danger);
}

.post-list__review {
  margin-top: 6px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-warning);
  word-break: break-word;
}

.post-list__review--removed {
  color: var(--color-danger);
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
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: var(--space-3);
  margin-left: auto;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.post-list__like {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  font: inherit;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
  background-color: transparent;
  cursor: pointer;
  transition:
    color 0.15s ease,
    background-color 0.15s ease;
}

.post-list__like:hover {
  color: var(--color-danger);
  background-color: color-mix(in srgb, currentColor 8%, transparent);
}

.post-list__like.is-liked {
  color: var(--color-danger);
}

.post-list__like:disabled {
  cursor: progress;
  opacity: 0.7;
}

.post-list__like:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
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
