<template>
  <div class="page">
    <PageTitle title="交流社区" description="浏览与发布内容；发帖、回复与互动能力待接入。">
      <template #actions>
        <!-- TODO: 发帖表单与审核规则未定义（§4.6 P-07）；操作本身需要登录 -->
        <el-tooltip content="发帖能力待接入（需登录）" placement="top">
          <el-button type="primary" @click="handlePost">
            <PenLine :size="16" />
            发帖
          </el-button>
        </el-tooltip>
      </template>
    </PageTitle>

    <!-- 发帖编辑卡（收起态占位） -->
    <section class="community__composer surface-card">
      <SectionHeader title="发布新帖" description="编辑器展开与提交逻辑待接入。" />
      <div class="community__composer-placeholder">
        <span class="community__composer-text">分享你的求职进展、学习方法或问题…</span>
        <el-button @click="handlePublish">发布</el-button>
      </div>
    </section>

    <!-- 帖子列表 -->
    <section class="community__list">
      <SectionHeader title="帖子" description="作者、摘要、时间与回复数来自本地样本，点击可进入详情。" />
      <PostList />
    </section>
  </div>
</template>

<script setup>
/**
 * 交流社区（规划文档 §4.6 P-07，模板 T2）
 * -------------------------------------------------
 * "发帖卡 + 帖子列表"结构；审核规则尚未定义，因此不做审核相关 UI。
 * 帖子列表来自 DEV mock，支持分页；发帖/发布走登录拦截。
 */
import { PenLine } from 'lucide-vue-next'

import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import PostList from './components/PostList.vue'
import { useAuthGuard } from '@/composables/useAuthGuard'

const { requireAuth } = useAuthGuard()

/** 发帖 / 发布：需要登录；已登录时提示编辑与审核规则待接入 */
function handlePost() {
  requireAuth(() => ElMessage.info('发帖编辑与审核规则待接入'))
}

function handlePublish() {
  requireAuth(() => ElMessage.info('发帖编辑与审核规则待接入'))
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

@media (max-width: 767px) {
  .community__composer-placeholder {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
