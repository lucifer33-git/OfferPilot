<template>
  <el-dialog
    v-model="visible"
    title="从链接导入学习资源"
    width="520px"
    append-to-body
    @closed="reset"
  >
    <div class="import-resource__form">
      <el-input
        v-model="url"
        clearable
        placeholder="https://example.com/article"
        :disabled="submitting"
        @keyup.enter="submit"
      />
      <p class="import-resource__hint">
        后端会抓取公开网页正文并转为 markdown；仅支持 http(s) 页面，登录后或付费内容无法抓取。
      </p>
    </div>

    <div v-if="submitting" class="import-resource__state">
      <el-skeleton :rows="2" animated />
      <p class="import-resource__hint">正在抓取页面，请稍候…</p>
    </div>

    <div v-else-if="successResource" class="import-resource__success">
      <p class="import-resource__success-title">导入成功</p>
      <p class="import-resource__success-name">{{ successResource.title }}</p>
      <p class="import-resource__success-meta">
        来源域名：{{ successResource.sourceDomain || '未返回' }}
        <span class="import-resource__external">
          <Globe2 :size="12" />
          来自外部链接
        </span>
      </p>
      <p class="import-resource__hint">
        已保存为「待整理」草稿，管理员发布后才会出现在资源列表。
      </p>
    </div>

    <div v-else-if="failure" class="import-resource__failure" role="alert">
      <p class="import-resource__failure-title">{{ failure.title }}</p>
      <p class="import-resource__failure-hint">{{ failure.hint }}</p>
    </div>

    <template #footer>
      <el-button @click="visible = false">{{ successResource ? '完成' : '取消' }}</el-button>
      <el-button
        type="primary"
        :loading="submitting"
        :disabled="Boolean(successResource)"
        @click="submit"
      >
        导入
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * URL 导入弹层
 * -------------------------------------------------
 * 前端先做协议预校验；提交后按后端错误码映射为
 * 地址不合法 / 抓取被拒绝 / 抓取超时 / 内容过大等可读原因，
 * 不统一显示成「网络错误」。
 */
import { computed, ref } from 'vue'
import { Globe2 } from 'lucide-vue-next'

import { describeImportError, importResourceFromUrl } from '@/api/learningResources'
import { useAdminAccess } from '@/composables/useAdminAccess'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'imported'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})

// 入口已经按角色隐藏；这里再做一次兜底，保证其他路径触发时给出明确权限提示
const { checkAdminAccess } = useAdminAccess()

const url = ref('')
const submitting = ref(false)
const successResource = ref(null)
const failure = ref(null)

function reset() {
  url.value = ''
  submitting.value = false
  successResource.value = null
  failure.value = null
}

function validateUrl(value) {
  try {
    const parsed = new URL(value.trim())
    if (!/^https?:$/.test(parsed.protocol)) {
      return '地址不合法，仅支持 http(s) 链接'
    }
    return ''
  } catch {
    return '地址不合法，请粘贴完整的 http(s) 链接'
  }
}

async function submit() {
  if (submitting.value) return
  failure.value = null
  successResource.value = null

  const allowed = await checkAdminAccess()
  if (!allowed) {
    failure.value = {
      title: '需要管理员权限',
      hint: '「从链接导入」仅管理员可用，如需使用请联系管理员。',
    }
    return
  }

  const raw = url.value.trim()
  if (!raw) {
    failure.value = { title: '请填写链接', hint: '粘贴一个公开可访问的网页地址后再导入。' }
    return
  }
  const invalid = validateUrl(raw)
  if (invalid) {
    failure.value = { title: '地址不合法', hint: invalid }
    return
  }

  submitting.value = true
  try {
    const resource = await importResourceFromUrl(raw)
    successResource.value = resource
    ElMessage.success('链接导入成功')
    emit('imported', resource)
  } catch (error) {
    const described = describeImportError(error)
    failure.value = { title: described.title, hint: described.hint }
    if (described.kind === 'unknown' && error?.message) {
      failure.value.hint = error.message
    }
  } finally {
    submitting.value = false
  }
}

</script>

<style scoped>
.import-resource__form {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.import-resource__hint {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.import-resource__state {
  margin-top: var(--space-3);
}

.import-resource__success,
.import-resource__failure {
  margin-top: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-control);
}

.import-resource__success {
  background-color: var(--color-fill-secondary);
}

.import-resource__success-title,
.import-resource__failure-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.import-resource__success-name {
  margin-top: 4px;
  font-size: 14px;
  line-height: 21px;
  color: var(--color-label);
}

.import-resource__success-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: 4px 0 var(--space-2);
  font-size: 12px;
  color: var(--color-label-secondary);
}

.import-resource__external {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.import-resource__failure {
  border: 1px solid var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 6%, transparent);
}

.import-resource__failure-title {
  color: var(--color-danger);
}

.import-resource__failure-hint {
  margin-top: 4px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-secondary);
}
</style>
