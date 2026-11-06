<template>
  <section class="ra-block">
    <SectionHeader
      title="项目经历"
      description="写入 GET/POST /api/v1/users/me/projects；最多 20 条，技术栈与要点会进入简历正文。"
    >
      <template #actions>
        <el-button size="small" type="primary" @click="openCreate">新增项目经历</el-button>
      </template>
    </SectionHeader>

    <div v-if="loading" class="ra-state"><el-skeleton :rows="2" animated /></div>

    <div v-else-if="loadError" class="ra-state">
      <p class="ra-error">{{ loadError }}</p>
      <el-button size="small" @click="load">重试</el-button>
    </div>

    <p v-else-if="!items.length" class="ra-empty">
      还没有项目经历；补一条后，生成的简历才会出现项目正文。
    </p>

    <ul v-else class="ra-list">
      <li v-for="item in items" :key="item.id" class="ra-item">
        <div class="ra-main">
          <p class="ra-title">{{ item.name }} <span class="ra-meta">{{ item.role }}</span></p>
          <p class="ra-meta">{{ item.start_date }} – {{ item.end_date || '至今' }}</p>
          <ul v-if="item.highlights?.length" class="ra-points">
            <li v-for="point in item.highlights" :key="point">{{ point }}</li>
          </ul>
          <p v-if="item.tech_stack?.length" class="ra-tech">
            <el-tag v-for="tech in item.tech_stack" :key="tech" size="small" effect="plain">{{ tech }}</el-tag>
          </p>
          <p v-if="item.description" class="ra-desc">{{ item.description }}</p>
        </div>
        <div class="ra-actions">
          <el-button size="small" @click="openEdit(item)">编辑</el-button>
          <el-button size="small" type="danger" plain @click="handleDelete(item)">删除</el-button>
        </div>
      </li>
    </ul>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑项目经历' : '新增项目经历'"
      width="560px"
      append-to-body
    >
      <el-form label-position="top" @submit.prevent>
        <div class="ra-row">
          <el-form-item label="项目名称" required>
            <el-input v-model="form.name" placeholder="如：校园二手交易平台" :maxlength="64" />
          </el-form-item>
          <el-form-item label="承担角色" required>
            <el-input v-model="form.role" placeholder="如：后端开发" :maxlength="32" />
          </el-form-item>
        </div>
        <div class="ra-row">
          <el-form-item label="开始日期" required>
            <el-date-picker
              v-model="form.startDate"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="YYYY-MM-DD"
              class="ra-date"
            />
          </el-form-item>
          <el-form-item label="结束日期">
            <el-date-picker
              v-model="form.endDate"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="留空表示进行中"
              class="ra-date"
            />
          </el-form-item>
        </div>
        <el-form-item label="技术栈">
          <el-input v-model="form.techStack" placeholder="逗号分隔，最多 20 项，如：FastAPI, MySQL, Redis" />
        </el-form-item>
        <el-form-item label="项目描述">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="2"
            :maxlength="1000"
            show-word-limit
            placeholder="项目背景与你的职责，最多 1000 字"
          />
        </el-form-item>
        <el-form-item label="成果要点">
          <el-input
            v-model="form.highlights"
            type="textarea"
            :rows="3"
            placeholder="一行一条，最多 5 条，每条不超过 100 字"
          />
        </el-form-item>
        <el-form-item label="作品 / 仓库链接">
          <el-input v-model="form.link" placeholder="https://..." :maxlength="512" />
        </el-form-item>
      </el-form>

      <p v-if="errorMessage" class="ra-error" role="alert">{{ errorMessage }}</p>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSubmit">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup>
/**
 * 个人中心 · 项目经历录入（真实接口）
 * -------------------------------------------------
 * 契约：GET/POST /users/me/projects、PATCH/DELETE .../{id}；
 * tech_stack / highlights 前端按行/逗号拆分，不改变后端字段结构。
 */
import { reactive, ref } from 'vue'

import {
  createProject,
  deleteProject,
  describeProfileError,
  listProjects,
  updateProject,
} from '@/api/profile'
import SectionHeader from '@/components/common/SectionHeader.vue'

const items = ref([])
const loading = ref(false)
const loadError = ref('')
const saving = ref(false)
const errorMessage = ref('')
const dialogVisible = ref(false)
const editingId = ref('')

const form = reactive({
  name: '',
  role: '',
  startDate: '',
  endDate: '',
  techStack: '',
  description: '',
  highlights: '',
  link: '',
})

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    items.value = await listProjects()
  } catch (error) {
    loadError.value = describeProfileError(error)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, {
    name: '',
    role: '',
    startDate: '',
    endDate: '',
    techStack: '',
    description: '',
    highlights: '',
    link: '',
  })
  editingId.value = ''
  errorMessage.value = ''
  dialogVisible.value = true
}

function openEdit(item) {
  Object.assign(form, {
    name: item.name || '',
    role: item.role || '',
    startDate: item.start_date || '',
    endDate: item.end_date || '',
    techStack: (item.tech_stack || []).join('，'),
    description: item.description || '',
    highlights: (item.highlights || []).join('\n'),
    link: item.link || '',
  })
  editingId.value = item.id
  errorMessage.value = ''
  dialogVisible.value = true
}

function splitTech(value) {
  return String(value || '')
    .split(/[,，、]/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function splitHighlights(value) {
  return String(value || '')
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

function validate() {
  if (!form.name.trim()) return '请填写项目名称'
  if (!form.role.trim()) return '请填写承担角色'
  if (!form.startDate) return '请选择开始日期'
  if (form.endDate && form.endDate < form.startDate) return '结束日期不能早于开始日期'

  const tech = splitTech(form.techStack)
  if (tech.length > 20) return '技术栈最多 20 项'
  if (tech.some((item) => item.length > 32)) return '技术栈单项不超过 32 个字符'

  const highlights = splitHighlights(form.highlights)
  if (highlights.length > 5) return '成果要点最多 5 条'
  if (highlights.some((item) => item.length > 100)) return '成果要点每条不超过 100 字'

  const link = form.link.trim()
  if (link && !/^https?:\/\//i.test(link)) return '链接需以 http:// 或 https:// 开头'
  return ''
}

function buildPayload() {
  return {
    name: form.name.trim(),
    role: form.role.trim(),
    start_date: form.startDate,
    end_date: form.endDate || null,
    description: form.description.trim() || null,
    tech_stack: splitTech(form.techStack),
    highlights: splitHighlights(form.highlights),
    link: form.link.trim() || null,
  }
}

async function handleSubmit() {
  if (saving.value) return
  errorMessage.value = ''
  const invalid = validate()
  if (invalid) {
    errorMessage.value = invalid
    return
  }

  saving.value = true
  try {
    const payload = buildPayload()
    if (editingId.value) await updateProject(editingId.value, payload)
    else await createProject(payload)
    dialogVisible.value = false
    ElMessage.success(editingId.value ? '项目经历已更新' : '项目经历已添加')
    await load()
  } catch (error) {
    errorMessage.value = describeProfileError(error)
  } finally {
    saving.value = false
  }
}

async function handleDelete(item) {
  try {
    await ElMessageBox.confirm(`确定删除项目「${item.name}」？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }

  try {
    await deleteProject(item.id)
    ElMessage.success('项目经历已删除')
    await load()
  } catch (error) {
    loadError.value = describeProfileError(error)
  }
}

load()
</script>
