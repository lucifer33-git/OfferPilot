<template>
  <el-dialog
    v-model="visible"
    :title="isEdit ? '编辑学习资源' : '新建学习资源'"
    width="960px"
    top="6vh"
    append-to-body
    class="resource-editor"
    @closed="reset"
  >
    <el-form label-position="top" class="resource-editor__form" @submit.prevent>
      <div class="resource-editor__row">
        <el-form-item label="标题" required class="resource-editor__grow">
          <el-input v-model="form.title" maxlength="120" show-word-limit />
        </el-form-item>
        <el-form-item label="分类" required class="resource-editor__category">
          <el-select v-model="form.category">
            <el-option
              v-for="item in RESOURCE_CATEGORIES"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
      </div>

      <div class="resource-editor__row">
        <el-form-item label="标签（逗号分隔）" class="resource-editor__grow">
          <el-input v-model="form.tags" placeholder="SQL, 数据分析, 面试" />
        </el-form-item>
        <el-form-item label="受众">
          <el-input v-model="form.audience" placeholder="如：数据分析初学者" />
        </el-form-item>
      </div>

      <div class="resource-editor__row">
        <el-form-item label="难度">
          <el-select v-model="form.level">
            <el-option
              v-for="item in RESOURCE_LEVEL_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="时长（分钟）">
          <el-input-number v-model="form.durationMinutes" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item label="排序权重">
          <el-input-number v-model="form.sortWeight" :min="0" :max="9999" />
        </el-form-item>
      </div>

      <el-form-item label="摘要">
        <el-input v-model="form.summary" maxlength="200" show-word-limit />
      </el-form-item>

      <div class="resource-editor__body">
        <div class="resource-editor__pane">
          <label class="resource-editor__label">正文 Markdown</label>
          <textarea
            v-model="form.bodyMarkdown"
            class="resource-editor__textarea"
            spellcheck="false"
            placeholder="# 标题&#10;&#10;正文支持标题、列表、代码块、表格、链接等常用语法"
          />
        </div>
        <div class="resource-editor__pane">
          <label class="resource-editor__label">预览</label>
          <div class="resource-editor__preview">
            <MarkdownView v-if="form.bodyMarkdown.trim()" :source="form.bodyMarkdown" />
            <p v-else class="resource-editor__preview-empty">在左侧输入 Markdown 后显示预览。</p>
          </div>
        </div>
      </div>

      <p v-if="errorMessage" class="resource-editor__error" role="alert">{{ errorMessage }}</p>
      <p v-if="isEdit" class="resource-editor__hint">
        保存后不会自动发布；需要在列表中点击「发布」才会在前台可见。
      </p>
    </el-form>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="save">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * 学习资源编辑器：等宽 textarea + 预览，不引入富文本编辑器。
 */
import { computed, reactive, ref, watch } from 'vue'

import MarkdownView from '@/components/common/MarkdownView.vue'
import {
  RESOURCE_CATEGORIES,
  RESOURCE_LEVEL_OPTIONS,
  createResource,
  describeAdminError,
  updateResource,
} from '@/api/learningResources'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  resource: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

const isEdit = computed(() => Boolean(props.resource?.id))
const saving = ref(false)
const errorMessage = ref('')

const form = reactive({
  title: '',
  category: '计算机类',
  tags: '',
  audience: '',
  level: 'BEGINNER',
  durationMinutes: 30,
  sortWeight: 0,
  summary: '',
  bodyMarkdown: '',
})

function reset() {
  errorMessage.value = ''
  saving.value = false
}

function fillForm(resource) {
  form.title = resource?.title || ''
  form.category = resource?.category || '计算机类'
  form.tags = (resource?.tags || []).join(', ')
  form.audience = resource?.audience || ''
  form.level = resource?.level || 'BEGINNER'
  form.durationMinutes = resource?.durationMinutes || 0
  form.sortWeight = resource?.sortWeight || 0
  form.summary = resource?.summary || ''
  form.bodyMarkdown = resource?.bodyMarkdown || ''
}

watch(
  () => [props.modelValue, props.resource],
  ([open]) => {
    if (!open) return
    errorMessage.value = ''
    fillForm(props.resource)
  },
  { immediate: true },
)

function buildPayload() {
  return {
    title: form.title.trim(),
    category: form.category,
    tags: form.tags
      .split(/[,，、]/)
      .map((tag) => tag.trim())
      .filter(Boolean),
    audience: form.audience.trim(),
    level: form.level,
    durationMinutes: form.durationMinutes,
    sortWeight: form.sortWeight,
    summary: form.summary.trim(),
    bodyMarkdown: form.bodyMarkdown,
  }
}

async function save() {
  if (saving.value) return
  errorMessage.value = ''
  const payload = buildPayload()
  if (!payload.title) {
    errorMessage.value = '标题不能为空'
    return
  }
  if (!payload.bodyMarkdown.trim()) {
    errorMessage.value = '正文不能为空'
    return
  }

  saving.value = true
  try {
    const saved = isEdit.value
      ? await updateResource(props.resource.id, payload)
      : await createResource(payload)
    ElMessage.success(isEdit.value ? '资源已保存' : '资源已创建（草稿）')
    emit('saved', saved)
    visible.value = false
  } catch (error) {
    errorMessage.value = describeAdminError(error)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.resource-editor__form {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.resource-editor__row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
}

.resource-editor__grow {
  flex: 1 1 240px;
}

.resource-editor__category {
  width: 180px;
}

.resource-editor__body {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--space-3);
  margin-top: var(--space-2);
}

.resource-editor__pane {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  min-width: 0;
}

.resource-editor__label {
  font-size: 12px;
  color: var(--color-label-secondary);
}

.resource-editor__textarea {
  min-height: 340px;
  padding: var(--space-3);
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  font-size: 13px;
  line-height: 20px;
  resize: vertical;
}

.resource-editor__textarea:focus {
  outline: 2px solid var(--color-accent);
  outline-offset: 1px;
}

.resource-editor__preview {
  min-height: 340px;
  max-height: 460px;
  padding: var(--space-3);
  overflow-y: auto;
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-control);
}

.resource-editor__preview-empty {
  font-size: 13px;
  color: var(--color-label-tertiary);
}

.resource-editor__error {
  font-size: 13px;
  color: var(--color-danger);
}

.resource-editor__hint {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .resource-editor__body {
    grid-template-columns: 1fr;
  }

  .resource-editor__textarea,
  .resource-editor__preview {
    min-height: 220px;
  }
}
</style>
