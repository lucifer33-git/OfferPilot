<template>
  <div class="page resource-admin">
    <PageTitle
      title="学习资源管理"
      description="仅管理员可见。发布后前台立即可见；下架后立即从学习规划页移除。"
    >
      <template #actions>
        <el-button :loading="importing" @click="pickMarkdownFiles">
          <FileUp :size="16" class="resource-admin__action-icon" />
          从 md 批量导入
        </el-button>
        <el-button type="primary" @click="openEditor()">
          <Plus :size="16" class="resource-admin__action-icon" />
          新建资源
        </el-button>
      </template>
    </PageTitle>

    <input
      ref="fileInput"
      type="file"
      accept=".md,text/markdown"
      multiple
      class="resource-admin__file-input"
      @change="handleFiles"
    />

    <section class="surface-card resource-admin__panel">
      <div class="resource-admin__filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索标题、标签或摘要"
          class="resource-admin__keyword"
        />
        <el-select v-model="status" clearable placeholder="全部状态" class="resource-admin__select">
          <el-option
            v-for="item in RESOURCE_STATUS_OPTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
        <el-select v-model="category" clearable placeholder="全部分类" class="resource-admin__select">
          <el-option
            v-for="item in RESOURCE_CATEGORIES"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </el-select>
      </div>

      <div v-if="loading" class="resource-admin__state">
        <el-skeleton :rows="5" animated />
      </div>

      <div v-else-if="error" class="resource-admin__state">
        <el-result icon="warning" title="资源列表加载失败" :sub-title="error">
          <template #extra>
            <el-button type="primary" @click="loadList">重试</el-button>
          </template>
        </el-result>
      </div>

      <div v-else-if="!items.length" class="resource-admin__state">
        <EmptyState
          title="没有符合条件的资源"
          description="调整筛选条件，或新建资源 / 从 md 文件批量导入。"
          :icon="BookOpen"
        />
      </div>

      <ul v-else class="resource-admin__list">
        <li v-for="item in items" :key="item.id" class="resource-admin__item">
          <div class="resource-admin__main">
            <div class="resource-admin__row">
              <p class="resource-admin__title">{{ item.title }}</p>
              <span class="resource-admin__status" :class="`is-${item.status.toLowerCase()}`">
                {{ item.statusLabel }}
              </span>
            </div>
            <p class="resource-admin__meta">
              {{ [item.category, item.levelLabel, item.durationMinutes && `约 ${item.durationMinutes} 分钟`].filter(Boolean).join(' · ') }}
            </p>
            <p v-if="item.summary" class="resource-admin__summary">{{ item.summary }}</p>
            <span v-if="item.tags.length" class="resource-admin__tags">
              <span v-for="tag in item.tags" :key="tag" class="resource-admin__tag">{{ tag }}</span>
            </span>
            <p v-if="auditText(item)" class="resource-admin__audit">{{ auditText(item) }}</p>
          </div>

          <div class="resource-admin__side">
            <span class="resource-admin__weight">权重 {{ item.sortWeight }}</span>
            <div class="resource-admin__actions">
              <el-button size="small" text @click="openEditor(item)">编辑</el-button>
              <el-button
                v-if="item.status !== 'PUBLISHED'"
                size="small"
                type="primary"
                :loading="busyId === item.id"
                @click="changeStatus(item, 'PUBLISHED')"
              >
                发布
              </el-button>
              <el-button
                v-else
                size="small"
                :loading="busyId === item.id"
                @click="changeStatus(item, 'ARCHIVED')"
              >
                下架
              </el-button>
            </div>
          </div>
        </li>
      </ul>

      <div v-if="!loading && !error" class="resource-admin__pagination">
        <span class="resource-admin__count">共 {{ total }} 条</span>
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
    </section>

    <div v-if="importResult" class="surface-card resource-admin__import-result">
      <p class="resource-admin__import-title">
        导入完成：成功 {{ importResult.imported }} 篇，失败 {{ importResult.failed }} 篇
      </p>
      <ul v-if="importResult.errors.length" class="resource-admin__import-errors">
        <li v-for="item in importResult.errors" :key="item.filename">
          {{ item.filename }}：{{ item.message }}
        </li>
      </ul>
    </div>

    <ResourceEditorDialog v-model="editorVisible" :resource="editingResource" @saved="handleSaved" />
  </div>
</template>

<script setup>
/**
 * 管理员学习资源管理页
 * -------------------------------------------------
 * 入口由 AppSidebar 按 role=ADMIN 控制；路由守卫再校验一次。
 * 列表含草稿/已发布/已归档；支持新建、编辑、发布/下架、权重与 md 批量导入。
 * 审计信息仅在后端返回 updated_by / updated_at 时展示。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { BookOpen, FileUp, Plus } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import {
  RESOURCE_CATEGORIES,
  RESOURCE_STATUS_OPTIONS,
  describeAdminError,
  getAdminResourceDetail,
  importMarkdownDocuments,
  listAdminResources,
  updateResourceStatus,
} from '@/api/learningResources'
import { useAsyncData } from '@/composables/useAsyncData'
import ResourceEditorDialog from './components/ResourceEditorDialog.vue'

const PAGE_SIZE = 10

const keyword = ref('')
const status = ref('')
const category = ref('')
const page = ref(1)
const busyId = ref('')
const editorVisible = ref(false)
const editingResource = ref(null)
const importing = ref(false)
const importResult = ref(null)
const fileInput = ref(null)

const { data, loading, error, load } = useAsyncData((params) => listAdminResources(params), null)
const items = computed(() => data.value?.items || [])
const total = computed(() => data.value?.total || 0)

function loadList() {
  load({
    page: page.value,
    pageSize: PAGE_SIZE,
    status: status.value,
    category: category.value,
    keyword: keyword.value.trim(),
  })
}

function handlePage(next) {
  page.value = next
  loadList()
}

function auditText(item) {
  if (!item.updatedBy && !item.updatedAt) return ''
  const time = item.updatedAt ? new Date(item.updatedAt).toLocaleString('zh-CN') : ''
  return [item.updatedBy && `最近由 ${item.updatedBy} 修改`, time].filter(Boolean).join(' · ')
}

async function openEditor(item = null) {
  if (!item) {
    editingResource.value = null
    editorVisible.value = true
    return
  }
  try {
    // 列表不含正文，编辑前按 id 取完整详情
    editingResource.value = await getAdminResourceDetail(item.id)
    editorVisible.value = true
  } catch (e) {
    ElMessage.error(describeAdminError(e))
  }
}

function handleSaved() {
  loadList()
}

async function changeStatus(item, nextStatus) {
  if (busyId.value) return
  const actionLabel = nextStatus === 'PUBLISHED' ? '发布' : '下架'
  try {
    await ElMessageBox.confirm(
      nextStatus === 'PUBLISHED'
        ? `发布后「${item.title}」会立即出现在前台资源列表。`
        : `下架后「${item.title}」会立即从前台资源列表移除。`,
      `确认${actionLabel}`,
      { confirmButtonText: actionLabel, cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }

  busyId.value = item.id
  try {
    await updateResourceStatus(item.id, nextStatus)
    ElMessage.success(`资源已${actionLabel}`)
    loadList()
  } catch (e) {
    ElMessage.error(describeAdminError(e))
  } finally {
    busyId.value = ''
  }
}

function pickMarkdownFiles() {
  fileInput.value?.click()
}

async function handleFiles(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  if (!files.length) return

  importing.value = true
  importResult.value = null
  try {
    const documents = await Promise.all(
      files.map(async (file) => ({ filename: file.name, content: await file.text() })),
    )
    importResult.value = await importMarkdownDocuments(documents)
    if (importResult.value.failed) {
      ElMessage.warning(`成功 ${importResult.value.imported} 篇，失败 ${importResult.value.failed} 篇`)
    } else {
      ElMessage.success(`已导入 ${importResult.value.imported} 篇草稿`)
    }
    loadList()
  } catch (e) {
    ElMessage.error(describeAdminError(e))
  } finally {
    importing.value = false
  }
}

let keywordTimer
watch(keyword, () => {
  clearTimeout(keywordTimer)
  keywordTimer = setTimeout(() => {
    page.value = 1
    loadList()
  }, 300)
})

watch([status, category], () => {
  page.value = 1
  loadList()
})

onMounted(loadList)
</script>

<style scoped>
.resource-admin__file-input {
  display: none;
}

.resource-admin__action-icon {
  margin-right: 4px;
}

.resource-admin__panel {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  padding: var(--space-4);
}

.resource-admin__filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.resource-admin__keyword {
  flex: 1 1 280px;
  max-width: 440px;
}

.resource-admin__select {
  width: 168px;
}

.resource-admin__state {
  padding: var(--space-3);
}

.resource-admin__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.resource-admin__item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.resource-admin__main {
  flex: 1;
  min-width: 0;
}

.resource-admin__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.resource-admin__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.resource-admin__status {
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  font-size: 11px;
}

.resource-admin__status.is-published {
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.resource-admin__status.is-draft {
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.resource-admin__status.is-archived {
  color: var(--color-label-tertiary);
  background-color: var(--color-fill-secondary);
}

.resource-admin__meta,
.resource-admin__audit {
  margin-top: 2px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.resource-admin__summary {
  margin-top: 2px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.resource-admin__tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 4px;
}

.resource-admin__tag {
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.resource-admin__side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: var(--space-2);
  flex-shrink: 0;
}

.resource-admin__weight {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.resource-admin__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 4px;
}

.resource-admin__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
}

.resource-admin__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.resource-admin__import-result {
  margin-top: var(--space-3);
  padding: var(--space-3);
}

.resource-admin__import-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.resource-admin__import-errors {
  margin: var(--space-2) 0 0;
  padding-left: 20px;
  font-size: 12px;
  line-height: 20px;
  color: var(--color-danger);
}

@media (max-width: 767px) {
  .resource-admin__item {
    flex-direction: column;
  }

  .resource-admin__side {
    align-items: flex-start;
    width: 100%;
  }

  .resource-admin__actions {
    justify-content: flex-start;
  }

  .resource-admin__select {
    width: 100%;
  }
}
</style>
