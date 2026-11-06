<template>
  <section class="ra-block">
    <SectionHeader
      title="教育经历"
      description="写入 GET/POST /api/v1/users/me/educations；最多 10 条，简历正文按开始时间倒序展示。"
    >
      <template #actions>
        <el-button size="small" type="primary" @click="openCreate">新增教育经历</el-button>
      </template>
    </SectionHeader>

    <div v-if="loading" class="ra-state"><el-skeleton :rows="2" animated /></div>

    <div v-else-if="loadError" class="ra-state">
      <p class="ra-error">{{ loadError }}</p>
      <el-button size="small" @click="load">重试</el-button>
    </div>

    <p v-else-if="!items.length" class="ra-empty">
      还没有教育经历；补一条后，生成的简历才会出现教育背景。
    </p>

    <ul v-else class="ra-list">
      <li v-for="item in items" :key="item.id" class="ra-item">
        <div class="ra-main">
          <p class="ra-title">
            {{ item.school }}
            <span class="ra-meta">{{ DEGREE_LABELS[item.degree] || item.degree }} · {{ item.major }}</span>
          </p>
          <p class="ra-meta">
            {{ formatPeriod(item) }}
            <template v-if="item.gpa !== null && item.gpa !== undefined"> · GPA {{ item.gpa }}</template>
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
      :title="editingId ? '编辑教育经历' : '新增教育经历'"
      width="520px"
      append-to-body
    >
      <el-form label-position="top" @submit.prevent>
        <div class="ra-row">
          <el-form-item label="学校" required>
            <el-input v-model="form.school" placeholder="如：上海财经大学" :maxlength="64" />
          </el-form-item>
          <el-form-item label="专业" required>
            <el-input v-model="form.major" placeholder="如：经济统计学" :maxlength="64" />
          </el-form-item>
        </div>
        <div class="ra-row">
          <el-form-item label="学历" required>
            <el-select v-model="form.degree" placeholder="请选择">
              <el-option v-for="item in DEGREE_OPTIONS" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </el-form-item>
          <el-form-item label="GPA">
            <el-input v-model="form.gpa" placeholder="0–5，可留空" inputmode="decimal" :maxlength="4" />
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
              placeholder="YYYY-MM-DD"
              :disabled="form.isCurrent"
              class="ra-date"
            />
          </el-form-item>
        </div>
        <el-form-item label="在读状态">
          <el-switch v-model="form.isCurrent" active-text="目前在读" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="2"
            :maxlength="200"
            show-word-limit
            placeholder="主修课程、排名、竞赛等，最多 200 字"
          />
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
 * 个人中心 · 教育经历录入（真实接口）
 * -------------------------------------------------
 * 契约：GET/POST /users/me/educations、PATCH/DELETE .../{id}；
 * 字段与后端 EducationBase 一致，前端不新增自造字段。
 */
import { reactive, ref } from 'vue'

import {
  createEducation,
  deleteEducation,
  describeProfileError,
  listEducations,
  updateEducation,
} from '@/api/profile'
import SectionHeader from '@/components/common/SectionHeader.vue'

const DEGREE_OPTIONS = [
  { value: 'ASSOCIATE', label: '专科' },
  { value: 'BACHELOR', label: '本科' },
  { value: 'MASTER', label: '硕士' },
  { value: 'DOCTOR', label: '博士' },
]
const DEGREE_LABELS = Object.fromEntries(DEGREE_OPTIONS.map((item) => [item.value, item.label]))

const items = ref([])
const loading = ref(false)
const loadError = ref('')
const saving = ref(false)
const errorMessage = ref('')
const dialogVisible = ref(false)
const editingId = ref('')

const form = reactive({
  school: '',
  major: '',
  degree: 'BACHELOR',
  startDate: '',
  endDate: '',
  isCurrent: false,
  gpa: '',
  description: '',
})

function formatPeriod(item) {
  const end = item.is_current ? '至今' : item.end_date || ''
  return end ? `${item.start_date} – ${end}` : item.start_date
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    items.value = await listEducations()
  } catch (error) {
    loadError.value = describeProfileError(error)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, {
    school: '',
    major: '',
    degree: 'BACHELOR',
    startDate: '',
    endDate: '',
    isCurrent: false,
    gpa: '',
    description: '',
  })
  editingId.value = ''
  errorMessage.value = ''
  dialogVisible.value = true
}

function openEdit(item) {
  Object.assign(form, {
    school: item.school || '',
    major: item.major || '',
    degree: item.degree || 'BACHELOR',
    startDate: item.start_date || '',
    endDate: item.end_date || '',
    isCurrent: Boolean(item.is_current),
    gpa: item.gpa === null || item.gpa === undefined ? '' : String(item.gpa),
    description: item.description || '',
  })
  editingId.value = item.id
  errorMessage.value = ''
  dialogVisible.value = true
}

/** 本地校验与后端 EducationBase 规则一致，避免明显错误打到接口 */
function validate() {
  if (!form.school.trim()) return '请填写学校'
  if (!form.major.trim()) return '请填写专业'
  if (!form.degree) return '请选择学历'
  if (!form.startDate) return '请选择开始日期'
  if (!form.isCurrent && !form.endDate) return '非在读经历需要填写结束日期'
  if (form.endDate && form.endDate < form.startDate) return '结束日期不能早于开始日期'
  if (form.gpa !== '') {
    const value = Number(form.gpa)
    if (!Number.isFinite(value) || value < 0 || value > 5) return 'GPA 需在 0–5 之间'
  }
  return ''
}

function buildPayload() {
  return {
    school: form.school.trim(),
    major: form.major.trim(),
    degree: form.degree,
    start_date: form.startDate,
    end_date: form.isCurrent ? null : form.endDate || null,
    is_current: form.isCurrent,
    gpa: form.gpa === '' ? null : Number(form.gpa),
    description: form.description.trim() || null,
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
    if (editingId.value) await updateEducation(editingId.value, payload)
    else await createEducation(payload)
    dialogVisible.value = false
    ElMessage.success(editingId.value ? '教育经历已更新' : '教育经历已添加')
    await load()
  } catch (error) {
    errorMessage.value = describeProfileError(error)
  } finally {
    saving.value = false
  }
}

async function handleDelete(item) {
  try {
    await ElMessageBox.confirm(`确定删除「${item.school} · ${item.major}」这条教育经历？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }

  try {
    await deleteEducation(item.id)
    ElMessage.success('教育经历已删除')
    await load()
  } catch (error) {
    loadError.value = describeProfileError(error)
  }
}

load()
</script>
