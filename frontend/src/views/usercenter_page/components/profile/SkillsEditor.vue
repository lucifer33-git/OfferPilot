<template>
  <section class="ra-block">
    <SectionHeader
      title="技能"
      description="覆盖式写入 PUT /api/v1/users/me/skills；最多 50 项，等级仅支持三档。"
    >
      <template #actions>
        <el-button size="small" @click="addRow">添加技能</el-button>
        <el-button size="small" type="primary" :loading="saving" @click="handleSave">保存技能</el-button>
      </template>
    </SectionHeader>

    <div v-if="loading" class="ra-state"><el-skeleton :rows="2" animated /></div>

    <div v-else-if="loadError" class="ra-state">
      <p class="ra-error">{{ loadError }}</p>
      <el-button size="small" @click="load">重试</el-button>
    </div>

    <template v-else>
      <p v-if="!rows.length" class="ra-empty">
        还没有技能；添加后简历会出现「技能」区块（等级会转成中文展示）。
      </p>

      <ul v-else class="ra-list">
        <li v-for="(row, index) in rows" :key="row.key" class="ra-skill-row">
          <el-input v-model="row.name" placeholder="技能名称，如 Python" :maxlength="64" class="ra-skill-name" />
          <el-select v-model="row.level" class="ra-skill-level">
            <el-option
              v-for="option in LEVEL_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
          <el-button text type="danger" @click="removeRow(index)">移除</el-button>
        </li>
      </ul>

      <p v-if="errorMessage" class="ra-error" role="alert">{{ errorMessage }}</p>

      <p class="ra-hint">技能采用「覆盖式更新」：保存时提交当前整张列表，删除行即从画像中移除。</p>
    </template>
  </section>
</template>

<script setup>
/**
 * 个人中心 · 技能录入（覆盖式更新）
 * -------------------------------------------------
 * 初始值取 `GET /users/me` 的 skills[]（与真实接口一致），
 * 保存时整表提交到 `PUT /users/me/skills`，后端先删后插。
 */
import { ref } from 'vue'

import { describeProfileError, getMyProfile, replaceSkills } from '@/api/profile'
import SectionHeader from '@/components/common/SectionHeader.vue'

const LEVEL_OPTIONS = [
  { value: 'BEGINNER', label: '了解' },
  { value: 'INTERMEDIATE', label: '掌握' },
  { value: 'ADVANCED', label: '熟练' },
]

const rows = ref([])
const loading = ref(false)
const loadError = ref('')
const saving = ref(false)
const errorMessage = ref('')
let rowSeq = 0

function toRows(skills) {
  return (skills || []).map((item) => ({
    key: `skill-${++rowSeq}`,
    name: item.name || '',
    level: item.level || 'BEGINNER',
  }))
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const user = await getMyProfile()
    rows.value = toRows(user?.skills)
  } catch (error) {
    loadError.value = describeProfileError(error)
  } finally {
    loading.value = false
  }
}

function addRow() {
  if (rows.value.length >= 50) {
    errorMessage.value = '技能最多 50 项'
    return
  }
  rows.value.push({ key: `skill-${++rowSeq}`, name: '', level: 'BEGINNER' })
}

function removeRow(index) {
  rows.value.splice(index, 1)
}

function validate() {
  const names = new Set()
  for (const row of rows.value) {
    const name = row.name.trim()
    if (!name) return '技能名称不能为空'
    if (names.has(name)) return `技能名称重复：${name}`
    if (!LEVEL_OPTIONS.some((option) => option.value === row.level)) return '技能等级不合法'
    names.add(name)
  }
  if (rows.value.length > 50) return '技能最多 50 项'
  return ''
}

async function handleSave() {
  if (saving.value) return
  errorMessage.value = ''
  const invalid = validate()
  if (invalid) {
    errorMessage.value = invalid
    return
  }

  saving.value = true
  try {
    const payload = rows.value.map((row) => ({ name: row.name.trim(), level: row.level }))
    const saved = await replaceSkills(payload)
    rows.value = toRows(saved)
    ElMessage.success('技能已保存')
  } catch (error) {
    errorMessage.value = describeProfileError(error)
  } finally {
    saving.value = false
  }
}

load()
</script>
