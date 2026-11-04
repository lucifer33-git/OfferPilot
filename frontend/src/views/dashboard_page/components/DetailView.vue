<template>
  <div class="page page--reading detail">
    <!-- 返回 + 标题 + 元信息 -->
    <RouterLink class="detail__back" :to="{ name: backRouteName }">
      <ArrowLeft :size="16" />
      <span>{{ backLabel }}</span>
    </RouterLink>

    <div v-if="loading" class="surface-card detail__state">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="error" class="surface-card detail__state">
      <el-result icon="warning" title="详情加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load(id)">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!data" class="surface-card detail__state">
      <EmptyState
        title="未找到该条数据"
        description="可能为空态场景或记录已被移除，可返回列表后重试。"
      />
    </div>

    <template v-else>
      <PageTitle
        :eyebrow="data.category || data.type || '详情'"
        :title="data.title"
        :description="subtitle"
      >
        <div class="detail__tags">
          <span v-for="tag in data.tags" :key="tag" class="detail__tag">{{ tag }}</span>
        </div>
      </PageTitle>

      <!-- 摘要与长文本：超长内容自动换行，不撑破阅读列 -->
      <section class="detail__section">
        <SectionHeader title="内容摘要" description="来自本地样本的完整正文。" />
        <div class="surface-card detail__body">
          <p v-if="data.summary">{{ data.summary }}</p>
          <p v-if="data.detail?.intro">{{ data.detail.intro }}</p>
          <p v-if="data.detail?.longText" class="detail__long">{{ data.detail.longText }}</p>
        </div>
      </section>

      <!-- 职责 / 要求 / 大纲：按数据形态渲染 -->
      <section v-if="listSections.length" class="detail__section">
        <SectionHeader title="要点拆解" description="岗位职责、能力要求或学习大纲。" />
        <div class="surface-card detail__body">
          <div v-for="group in listSections" :key="group.title" class="detail__group">
            <p class="detail__group-title">{{ group.title }}</p>
            <ul class="detail__list">
              <li v-for="item in group.items" :key="item">{{ item }}</li>
            </ul>
          </div>
        </div>
      </section>

      <!-- 文档链接 -->
      <section class="detail__section">
        <SectionHeader title="相关文档" description="原始文档与补充资料。" />
        <div class="surface-card">
          <ul v-if="documents.length" class="detail__docs">
            <li v-for="doc in documents" :key="doc.url">
              <a class="detail__doc" :href="doc.url" target="_blank" rel="noreferrer">
                <FileText :size="16" />
                <span>{{ doc.label }}</span>
                <ExternalLink :size="14" />
              </a>
            </li>
          </ul>
          <EmptyState v-else title="暂无文档链接" description="该条数据未配置文档。" />
        </div>
      </section>

      <!-- 实践内容 -->
      <section class="detail__section">
        <SectionHeader title="实践内容" description="可执行的练习任务，加载失败时提供新窗口兜底。" />
        <div v-if="practice" class="surface-card detail__practice">
          <p class="detail__practice-title">{{ practice.title }}</p>
          <p class="detail__practice-meta">{{ practice.duration }} · {{ practice.outcome }}</p>
          <ol class="detail__list detail__list--ordered">
            <li v-for="step in practice.steps" :key="step">{{ step }}</li>
          </ol>
        </div>
        <div v-else class="detail__embed" role="status">
          <span class="detail__embed-text">该条数据暂无实践内容</span>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
/**
 * 详情页模板（规划文档 §4.6 P-04 / P-06）
 * -------------------------------------------------
 * 数据详情与学习详情复用同一阅读模板（最大 760px 阅读列）。
 * 通过路由 props 接收 id；from 区分"返回学习规划"还是"返回数据看板"。
 * 数据来自 DEV mock，覆盖 loading / error / empty / normal 四态。
 */
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import { ArrowLeft, ExternalLink, FileText } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getDashboardDetail, getStudyDetail } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'

const props = defineProps({
  // 来自路由参数（props:true）
  id: { type: [String, Number], required: true },
  // 来源模块：dashboard（默认）/ study-plan
  from: { type: String, default: 'dashboard' },
})

const fetcher = computed(() =>
  props.from === 'study-plan' ? getStudyDetail : getDashboardDetail,
)

const { data, loading, error, load } = useAsyncData((id) => fetcher.value(id), null)

const backRouteName = computed(() => (props.from === 'study-plan' ? 'study-plan' : 'dashboard'))
const backLabel = computed(() => (props.from === 'study-plan' ? '返回学习规划' : '返回数据看板'))

/** 副标题：岗位显示公司/地点/薪资，学习资源显示来源/时长/难度 */
const subtitle = computed(() => {
  if (!data.value) return ''
  if (props.from === 'study-plan') {
    return [data.value.provider, data.value.duration, data.value.level].filter(Boolean).join(' · ')
  }
  return [data.value.company, data.value.location, data.value.salary].filter(Boolean).join(' · ')
})

const listSections = computed(() => {
  if (!data.value) return []
  const detail = data.value.detail || {}
  const groups = []
  if (detail.responsibilities?.length) groups.push({ title: '岗位职责', items: detail.responsibilities })
  if (detail.requirements?.length) groups.push({ title: '能力要求', items: detail.requirements })
  if (detail.outline?.length) groups.push({ title: '学习大纲', items: detail.outline })
  return groups
})

const documents = computed(() => data.value?.detail?.documents || [])
const practice = computed(() => data.value?.detail?.practice || null)

onMounted(() => load(props.id))
</script>

<style scoped>
.detail {
  gap: var(--space-5);
}

.detail__back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  width: fit-content;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.detail__back:hover {
  color: var(--color-accent);
}

.detail__state {
  padding: var(--space-4);
}

.detail__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: var(--space-2);
}

.detail__tag {
  padding: 2px 10px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.detail__section {
  display: flex;
  flex-direction: column;
}

.detail__body {
  padding: var(--space-4);
  font-size: 14px;
  line-height: 24px;
  color: var(--color-label-secondary);
}

.detail__body p + p {
  margin-top: var(--space-3);
}

/* 超长文本：强制换行，避免撑破 760px 阅读列 */
.detail__long {
  padding: var(--space-3);
  border-radius: var(--radius-card);
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
  overflow-wrap: anywhere;
}

.detail__group + .detail__group {
  margin-top: var(--space-4);
}

.detail__group-title {
  margin-bottom: var(--space-2);
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.detail__list {
  margin: 0;
  padding-left: 1.2em;
  font-size: 13px;
  line-height: 22px;
  color: var(--color-label-secondary);
}

.detail__list--ordered {
  margin-top: var(--space-2);
}

.detail__docs {
  margin: 0;
  padding: var(--space-3);
  list-style: none;
}

.detail__doc {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 10px 0;
  font-size: 14px;
  color: var(--color-label);
}

.detail__doc:hover {
  color: var(--color-accent);
}

.detail__practice {
  padding: var(--space-4);
}

.detail__practice-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.detail__practice-meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.detail__embed {
  display: flex;
  align-items: center;
  justify-content: center;
  aspect-ratio: 16 / 9;
  border-radius: var(--radius-card);
  border: 1px dashed var(--color-separator);
  background-color: var(--color-surface-secondary);
}

.detail__embed-text {
  font-size: 13px;
  color: var(--color-label-tertiary);
}
</style>
