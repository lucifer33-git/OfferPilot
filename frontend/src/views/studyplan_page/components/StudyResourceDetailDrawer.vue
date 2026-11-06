<template>
  <el-drawer
    v-model="visible"
    title="资源详情"
    size="560px"
    append-to-body
    class="resource-detail-drawer"
  >
    <div v-if="loading" class="resource-detail__state">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="error" class="resource-detail__state">
      <p class="resource-detail__error">{{ error }}</p>
      <el-button size="small" @click="load">重试</el-button>
    </div>

    <template v-else-if="resource">
      <header class="resource-detail__head">
        <div class="resource-detail__badges">
          <span class="resource-detail__category">{{ resource.category }}</span>
          <span v-if="resource.isExternal" class="resource-detail__external">
            <Globe2 :size="12" />
            来自外部链接
          </span>
        </div>
        <h2 class="resource-detail__title">{{ resource.title }}</h2>
        <p class="resource-detail__meta">{{ metaText }}</p>
        <p v-if="resource.isExternal && resource.sourceDomain" class="resource-detail__source">
          来源域名：
          <a
            v-if="resource.sourceUrl"
            :href="resource.sourceUrl"
            target="_blank"
            rel="noopener noreferrer"
          >{{ resource.sourceDomain }}</a>
          <span v-else>{{ resource.sourceDomain }}</span>
        </p>
        <span v-if="resource.tags.length" class="resource-detail__tags">
          <span v-for="tag in resource.tags" :key="tag" class="resource-detail__tag">{{ tag }}</span>
        </span>
      </header>

      <div v-if="resource.status && resource.status !== 'PUBLISHED'" class="resource-detail__notice">
        该资源当前状态为「{{ resource.statusLabel }}」，前台仅展示已发布内容。
      </div>

      <MarkdownView v-if="resource.bodyMarkdown" :source="resource.bodyMarkdown" />
      <p v-else class="resource-detail__empty">该资源暂无正文内容。</p>
    </template>
  </el-drawer>
</template>

<script setup>
/**
 * 资源详情抽屉：正文由 MarkdownView 转义渲染，不把原文塞进其它 v-html。
 */
import { computed, ref, watch } from 'vue'
import { Globe2 } from 'lucide-vue-next'

import MarkdownView from '@/components/common/MarkdownView.vue'
import { getResourceDetail } from '@/api/learningResources'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  resourceId: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const resource = ref(null)
const loading = ref(false)
const error = ref('')

const metaText = computed(() =>
  [
    resource.value?.levelLabel,
    resource.value?.durationMinutes ? `约 ${resource.value.durationMinutes} 分钟` : '',
    resource.value?.audience,
  ]
    .filter(Boolean)
    .join(' · '),
)

async function load() {
  if (!props.resourceId) return
  loading.value = true
  error.value = ''
  try {
    resource.value = await getResourceDetail(props.resourceId)
  } catch (e) {
    resource.value = null
    error.value = e?.message || '资源详情加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.modelValue, props.resourceId],
  ([open, id]) => {
    if (!open || !id) return
    // 列表里已有摘要，但正文只在详情接口返回，打开时按需拉取
    load()
  },
  { immediate: true },
)
</script>

<style scoped>
.resource-detail__state {
  padding: var(--space-3);
}

.resource-detail__error {
  margin-bottom: var(--space-3);
  font-size: 13px;
  line-height: 20px;
  color: var(--color-danger);
}

.resource-detail__head {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding-bottom: var(--space-3);
  border-bottom: 1px solid var(--color-separator);
}

.resource-detail__badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.resource-detail__category,
.resource-detail__external {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
}

.resource-detail__category {
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.resource-detail__external {
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.resource-detail__title {
  font-size: 19px;
  line-height: 27px;
  font-weight: 600;
  color: var(--color-label);
}

.resource-detail__meta,
.resource-detail__source {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.resource-detail__source a {
  color: var(--color-accent);
  text-decoration: none;
}

.resource-detail__tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
}

.resource-detail__tag {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.resource-detail__notice {
  margin: var(--space-3) 0;
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-control);
  font-size: 12px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.resource-detail__empty {
  margin-top: var(--space-3);
  font-size: 13px;
  color: var(--color-label-tertiary);
}
</style>
