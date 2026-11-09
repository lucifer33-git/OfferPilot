<template>
  <div class="page page--reading post">
    <RouterLink class="post__back" :to="{ name: 'community' }">
      <ArrowLeft :size="16" />
      <span>返回交流社区</span>
    </RouterLink>

    <div v-if="loading" class="surface-card post__state">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="error" class="surface-card post__state">
      <el-result icon="warning" title="帖子加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load(postId)">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!post" class="surface-card post__state">
      <EmptyState
        title="未找到该帖子"
        description="可能为空态场景或帖子已删除，可返回列表后重试。"
        :icon="MessageCircle"
      />
    </div>

    <template v-else>
      <PageTitle :title="post.title" :description="meta">
        <div class="post__tags">
          <span v-for="tag in post.tags" :key="tag" class="post__tag">{{ tag }}</span>
        </div>
      </PageTitle>

      <!-- 点赞：仅已发布帖子可操作；待审 / 已下架帖子只展示计数 -->
      <div class="post__actions">
        <button
          v-if="post.status === 'PUBLISHED'"
          type="button"
          class="post__like"
          :class="{ 'is-liked': post.likedByMe }"
          :aria-pressed="post.likedByMe"
          :aria-label="post.likedByMe ? '取消点赞' : '点赞'"
          :disabled="liking"
          @click="toggleLike"
        >
          <Heart
            :size="16"
            :stroke-width="2"
            :fill="post.likedByMe ? 'currentColor' : 'none'"
          />
          <span>{{ post.likes }} 赞</span>
        </button>
        <span v-else class="post__like post__like--static">{{ post.likes }} 赞</span>
      </div>

      <!-- 作者本人可见的待审 / 已处置状态，避免内容静默消失 -->
      <div v-if="post.status !== 'PUBLISHED'" class="post__review" :class="`post__review--${reviewState.tone}`">
        <span class="post__review-badge">{{ reviewState.label }}</span>
        <p class="post__review-text">{{ reviewState.detail }}</p>
      </div>

      <!-- 正文：超长文本自动换行 -->
      <article class="surface-card post__body">
        <p>{{ post.body }}</p>
      </article>

      <!-- 回复列表 -->
      <section class="post__replies">
        <SectionHeader title="回复" :description="`共 ${post.replies?.length || 0} 条回复，按时间排序。`" />
        <ul v-if="post.replies?.length" class="post__reply-list">
          <li v-for="reply in post.replies" :key="reply.id" class="surface-card post__reply">
            <div class="post__reply-head">
              <span class="post__reply-avatar">{{ reply.author.avatarText }}</span>
              <div>
                <p class="post__reply-name">{{ reply.author.name }}</p>
                <p class="post__reply-school">{{ reply.author.school }}</p>
              </div>
              <span
                v-if="reply.status !== 'PUBLISHED'"
                class="post__reply-badge"
                :class="`post__reply-badge--${replyState(reply).tone}`"
              >
                {{ replyState(reply).label }}
              </span>
              <span class="post__reply-time">{{ reply.createdAt }}</span>
            </div>
            <p class="post__reply-content">{{ reply.content }}</p>
            <p
              v-if="reply.status !== 'PUBLISHED'"
              class="post__reply-review"
              :class="`post__reply-review--${replyState(reply).tone}`"
            >
              {{ replyState(reply).detail }}
            </p>
            <div class="post__reply-foot">
              <button
                v-if="reply.status === 'PUBLISHED'"
                type="button"
                class="post__reply-like"
                :class="{ 'is-liked': reply.likedByMe }"
                :aria-pressed="reply.likedByMe"
                :aria-label="reply.likedByMe ? '取消点赞评论' : '点赞评论'"
                :disabled="likingCommentId === reply.id"
                @click="toggleCommentLike(reply)"
              >
                <Heart
                  :size="13"
                  :stroke-width="2"
                  :fill="reply.likedByMe ? 'currentColor' : 'none'"
                />
                <span>{{ reply.likes }}</span>
              </button>
              <span v-else class="post__reply-like post__reply-like--static">
                {{ reply.likes }} 赞
              </span>
            </div>
          </li>
        </ul>
        <div v-else class="surface-card">
          <EmptyState
            title="还没有回复"
            description="当前帖子暂无回复样本。"
            :icon="MessageCircle"
          />
        </div>
      </section>
    </template>

    <!-- 回复编辑框：发送走真实评论接口，并按审核三态反馈 -->
    <section class="post__composer">
      <el-input
        v-model="replyDraft"
        type="textarea"
        :rows="3"
        resize="none"
        maxlength="1000"
        show-word-limit
        placeholder="写下你的回复…"
        aria-label="回复内容"
      />
      <div class="post__composer-actions">
        <el-button type="primary" :loading="sending" :disabled="sending" @click="handleReply">
          发送回复
        </el-button>
      </div>
    </section>
  </div>
</template>

<script setup>
/**
 * 帖子详情（规划文档 §4.6 P-08，模板 T3）
 * -------------------------------------------------
 * 阅读列（最大 760px）+ 回复列表 + 回复编辑框。
 * 帖子与回复来自 `GET /community/posts/{id}`（api/community.js 适配）；
 * 评论提交走 `POST /community/posts/{id}/comments`：
 * allow 直接出现在回复列表；flag 提示「已提交，待审核」；block 展示可读原因。
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { ArrowLeft, Heart, MessageCircle } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import {
  createComment,
  describeCommunityError,
  describeReviewState,
  getPostDetail,
  likeComment,
  likePost,
  unlikeComment,
  unlikePost,
} from '@/api/community'
import { useAsyncData } from '@/composables/useAsyncData'
import { useAuthGuard } from '@/composables/useAuthGuard'

const props = defineProps({
  id: { type: [String, Number], required: true },
})

const postId = computed(() => props.id)
const { data: post, loading, error, load } = useAsyncData((id) => getPostDetail(id), null)

const meta = computed(() => {
  if (!post.value) return ''
  return `${post.value.author.name} · ${post.value.author.school} · ${post.value.createdAt}`
})

/** 帖子本身的审核状态（作者本人可见） */
const reviewState = computed(() => describeReviewState(post.value || {}))

/** 回复的审核状态 */
function replyState(reply) {
  return describeReviewState(reply)
}

const replyDraft = ref('')
const sending = ref(false)
const liking = ref(false)
const likingCommentId = ref('')
const { requireAuth } = useAuthGuard()

/** 点赞 / 取消点赞：乐观更新 + 用接口返回值校准，失败回滚 */
async function toggleLike() {
  const current = post.value
  if (!current || current.status !== 'PUBLISHED' || liking.value) return
  if (!requireAuth()) return

  const nextLiked = !current.likedByMe
  const previousLikes = current.likes
  liking.value = true
  current.likedByMe = nextLiked
  current.likes = Math.max(0, previousLikes + (nextLiked ? 1 : -1))

  try {
    const result = nextLiked ? await likePost(current.id) : await unlikePost(current.id)
    current.likedByMe = result.liked
    current.likes = result.likes
  } catch (err) {
    current.likedByMe = !nextLiked
    current.likes = previousLikes
    ElMessage.error(describeCommunityError(err, '点赞'))
  } finally {
    liking.value = false
  }
}

/** 评论点赞 / 取消点赞：与帖子点赞同样的乐观更新与回滚策略 */
async function toggleCommentLike(reply) {
  if (reply.status !== 'PUBLISHED' || likingCommentId.value === reply.id) return
  if (!requireAuth()) return

  const nextLiked = !reply.likedByMe
  const previousLikes = reply.likes
  likingCommentId.value = reply.id
  reply.likedByMe = nextLiked
  reply.likes = Math.max(0, previousLikes + (nextLiked ? 1 : -1))

  try {
    const result = nextLiked
      ? await likeComment(reply.id)
      : await unlikeComment(reply.id)
    reply.likedByMe = result.liked
    reply.likes = result.likes
  } catch (err) {
    reply.likedByMe = !nextLiked
    reply.likes = previousLikes
    ElMessage.error(describeCommunityError(err, '点赞'))
  } finally {
    likingCommentId.value = ''
  }
}

async function handleReply() {
  if (!requireAuth()) return
  const body = replyDraft.value.trim()
  if (body.length < 2) {
    ElMessage.warning('回复至少 2 个字符')
    return
  }

  sending.value = true
  try {
    const { moderation } = await createComment(postId.value, body)
    if (moderation?.decision === 'flag') {
      // 待审评论只对作者本人可见；刷新后会在 replies 中带上「审核中」
      const reason = moderation?.reason ? `：${moderation.reason}` : ''
      ElMessage.warning(`已提交，审核中${reason}`)
      await load(postId.value)
    } else {
      ElMessage.success('回复已发布')
      await load(postId.value)
    }
    replyDraft.value = ''
  } catch (err) {
    ElMessage.error(describeCommunityError(err))
  } finally {
    sending.value = false
  }
}

onMounted(() => load(postId.value))
</script>

<style scoped>
.post {
  gap: var(--space-5);
}

.post__back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  width: fit-content;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.post__back:hover {
  color: var(--color-accent);
}

.post__state {
  padding: var(--space-4);
}

.post__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: var(--space-2);
}

.post__tag {
  padding: 2px 10px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 8%, transparent);
}

.post__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.post__like {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-pill);
  font: inherit;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
  background-color: var(--color-surface);
  cursor: pointer;
  transition:
    color 0.15s ease,
    border-color 0.15s ease,
    background-color 0.15s ease;
}

.post__like:hover {
  color: var(--color-danger);
  border-color: currentColor;
}

.post__like.is-liked {
  color: var(--color-danger);
  border-color: currentColor;
  background-color: color-mix(in srgb, currentColor 8%, transparent);
}

.post__like:disabled {
  cursor: progress;
  opacity: 0.7;
}

.post__like--static {
  cursor: default;
}

.post__like:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

.post__review {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  background-color: color-mix(in srgb, var(--color-warning) 10%, var(--color-surface));
}

.post__review--removed {
  background-color: color-mix(in srgb, var(--color-danger) 8%, var(--color-surface));
}

.post__review-badge {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 600;
  line-height: 18px;
  color: var(--color-warning);
  background-color: var(--color-surface);
}

.post__review--removed .post__review-badge {
  color: var(--color-danger);
}

.post__review-text {
  flex: 1 1 260px;
  font-size: 13px;
  line-height: 19px;
  color: var(--color-label-secondary);
  word-break: break-word;
}

.post__body {
  padding: var(--space-5);
  font-size: 15px;
  line-height: 26px;
  color: var(--color-label-secondary);
  overflow-wrap: anywhere;
}

.post__replies {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.post__reply-list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.post__reply {
  padding: var(--space-3);
}

.post__reply-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.post__reply-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-label);
  background-color: var(--color-fill);
}

.post__reply-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.post__reply-school,
.post__reply-time {
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.post__reply-time {
  margin-left: auto;
}

.post__reply-content {
  margin-top: var(--space-2);
  font-size: 13px;
  line-height: 22px;
  color: var(--color-label-secondary);
}

.post__reply-badge {
  margin-left: auto;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 17px;
  color: var(--color-warning);
  background-color: color-mix(in srgb, var(--color-warning) 10%, var(--color-surface));
}

.post__reply-badge--removed {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 8%, var(--color-surface));
}

.post__reply-time {
  margin-left: 0;
}

.post__reply-review {
  margin-top: 6px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-warning);
  word-break: break-word;
}

.post__reply-review--removed {
  color: var(--color-danger);
}

.post__reply-foot {
  display: flex;
  justify-content: flex-end;
  margin-top: 6px;
}

.post__reply-like {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 8px;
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

.post__reply-like:hover {
  color: var(--color-danger);
  background-color: color-mix(in srgb, currentColor 8%, transparent);
}

.post__reply-like.is-liked {
  color: var(--color-danger);
}

.post__reply-like:disabled {
  cursor: progress;
  opacity: 0.7;
}

.post__reply-like--static {
  cursor: default;
}

.post__reply-like:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

.post__composer {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.post__composer-actions {
  display: flex;
  justify-content: flex-end;
}
</style>
