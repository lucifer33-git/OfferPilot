<template>
  <div class="page">
    <PageTitle title="交流社区" description="浏览与发布内容；发帖与评论会经过隐式内容审核。">
      <template #actions>
        <el-button type="primary" @click="openComposer">
          <PenLine :size="16" />
          发帖
        </el-button>
      </template>
    </PageTitle>

    <!-- 发帖入口卡：点击后展开编辑弹窗，提交走真实接口 -->
    <section class="community__composer surface-card">
      <SectionHeader title="发布新帖" description="分享求职进展、学习方法或问题；提交后自动审核。" />
      <div class="community__composer-placeholder">
        <span class="community__composer-text">有什么想和同学交流的？</span>
        <el-button @click="openComposer">开始写</el-button>
      </div>
    </section>

    <!-- 帖子列表；待审核状态由发帖结果本地前置展示 -->
    <section class="community__list">
      <SectionHeader
        title="帖子"
        description="列表展示已发布内容；自己刚提交且待审核的帖子会标记为「待审核」。"
      />
      <PostList ref="listRef" :pending-posts="pendingPosts" />
    </section>

    <el-dialog v-model="composerVisible" title="发布新帖" width="560px" append-to-body>
      <el-form label-position="top">
        <el-form-item label="标题" required>
          <el-input
            v-model="form.title"
            maxlength="120"
            show-word-limit
            placeholder="2–120 个字符"
          />
        </el-form-item>
        <el-form-item label="正文" required>
          <el-input
            v-model="form.body"
            type="textarea"
            :rows="6"
            resize="none"
            maxlength="2000"
            show-word-limit
            placeholder="2–2000 个字符"
          />
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="form.tags" placeholder="用逗号分隔，最多 5 个" />
        </el-form-item>
      </el-form>
      <p class="community__hint">
        审核结果：正常内容直接发布；疑似敏感内容进入待审核；违规内容会被拒绝并给出原因。
      </p>
      <template #footer>
        <el-button @click="composerVisible = false">取消</el-button>
        <el-button type="primary" :loading="publishing" @click="handlePublish">发布</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 交流社区（规划文档 §4.6 P-07，模板 T2）
 * -------------------------------------------------
 * - 列表 / 详情来自 `GET /community/posts`（camelCase + data.list，适配层在 api/community.js）；
 * - 发帖走 `POST /community/posts`，按审核三态反馈：
 *   allow → 已发布并刷新列表；flag → 提示「已提交，待审核」并本地前置展示待审帖；
 *   block → 展示 422/80003 的可读原因，不显示成网络错误；
 * - 发帖需要登录，沿用 requireAuth 流程。
 */
import { reactive, ref } from 'vue'
import { PenLine } from 'lucide-vue-next'

import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import PostList from './components/PostList.vue'
import { createPost, describeCommunityError } from '@/api/community'
import { useAuthGuard } from '@/composables/useAuthGuard'

const { requireAuth } = useAuthGuard()

const composerVisible = ref(false)
const publishing = ref(false)
const listRef = ref(null)
/** 被审核标记为待审的自己的帖子：接口列表不返回，本地前置展示 */
const pendingPosts = ref([])
const form = reactive({ title: '', body: '', tags: '' })

function openComposer() {
  requireAuth(() => {
    composerVisible.value = true
  })
}

/** 标签输入：逗号/顿号分隔，去重后最多 5 个 */
function parseTags(value) {
  const items = String(value || '')
    .split(/[,，、]/)
    .map((item) => item.trim())
    .filter(Boolean)
  return [...new Set(items)].slice(0, 5)
}

function resetForm() {
  form.title = ''
  form.body = ''
  form.tags = ''
}

async function handlePublish() {
  if (!requireAuth()) return
  const title = form.title.trim()
  const body = form.body.trim()
  if (title.length < 2 || body.length < 2) {
    ElMessage.warning('标题和正文至少 2 个字符')
    return
  }

  publishing.value = true
  try {
    const { post, moderation } = await createPost({ title, body, tags: parseTags(form.tags) })
    if (moderation?.decision === 'flag') {
      pendingPosts.value = [post, ...pendingPosts.value]
      ElMessage.warning('已提交，待审核')
    } else {
      ElMessage.success('已发布')
      // 已发布内容由接口列表返回，重新拉取保证分页与排序一致
      listRef.value?.refresh()
    }
    composerVisible.value = false
    resetForm()
  } catch (err) {
    // block 的 80003 与字段错误都展示可读文案，不落到「网络错误」
    ElMessage.error(describeCommunityError(err))
  } finally {
    publishing.value = false
  }
}
</script>

<style scoped>
.community__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.community__composer-placeholder {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.community__composer-text {
  font-size: 13px;
  color: var(--color-label-tertiary);
}

.community__hint {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .community__composer-placeholder {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
