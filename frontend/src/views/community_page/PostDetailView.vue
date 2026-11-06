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
              <span class="post__reply-time">{{ reply.createdAt }}</span>
            </div>
            <p class="post__reply-content">{{ reply.content }}</p>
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
import { ArrowLeft, MessageCircle } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { createComment, describeCommunityError, getPostDetail } from '@/api/community'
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

const replyDraft = ref('')
const sending = ref(false)
const { requireAuth } = useAuthGuard()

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
      // 待审核评论不会出现在详情 replies 中，明确告知用户处理状态
      ElMessage.warning('已提交，待审核')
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
