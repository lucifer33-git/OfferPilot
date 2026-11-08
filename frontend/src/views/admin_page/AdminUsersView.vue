<template>
  <div class="page page--editorial admin-users">
    <PageTitle
      eyebrow="Admin · 管理员管理"
      title="管理员管理"
      description="按完整学号授予或变更角色、指定学校、撤销管理权限。仅超级管理员可见，权限最终由后端校验。"
    />

    <section class="surface-card admin-users__panel">
      <h2 class="text-title-2 admin-users__heading">角色说明</h2>
      <ul class="admin-users__roles">
        <li>
          <span class="admin-users__role-name">学校管理员</span>
          <span class="admin-users__role-desc">仅管理本校的资源与反馈，不能越权查看其他学校。</span>
        </li>
        <li>
          <span class="admin-users__role-name">超级管理员</span>
          <span class="admin-users__role-desc">可管理全部学校，并可授予或撤销管理员身份。</span>
        </li>
      </ul>
    </section>

    <section class="surface-card admin-users__panel">
      <h2 class="text-title-2 admin-users__heading">授予 / 变更角色</h2>
      <el-form
        ref="assignFormRef"
        :model="assignForm"
        :rules="assignRules"
        label-position="top"
        class="admin-users__form"
        @submit.prevent="handleAssign"
      >
        <el-form-item label="学号" prop="studentId">
          <el-input
            v-model="assignForm.studentId"
            placeholder="10 位学号"
            inputmode="numeric"
            :maxlength="10"
            autocomplete="off"
          />
        </el-form-item>
        <el-form-item label="目标角色" prop="role">
          <el-select v-model="assignForm.role" class="admin-users__select">
            <el-option
              v-for="item in ASSIGNABLE_ROLE_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item v-if="assignForm.role === ROLE.SCHOOL_ADMIN" label="所属学校" prop="schoolKey">
          <el-select v-model="assignForm.schoolKey" placeholder="请选择学校" class="admin-users__select">
            <el-option
              v-for="item in SCHOOL_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <div class="admin-users__form-actions">
          <el-button type="primary" round :loading="assigning" native-type="submit">
            确认变更
          </el-button>
        </div>
      </el-form>
      <p class="admin-users__hint">
        后端只接受授予 / 变更为学校管理员或超级管理员；学校管理员必须指定学校。撤销请使用下方独立操作。
      </p>
    </section>

    <section class="surface-card admin-users__panel">
      <h2 class="text-title-2 admin-users__heading">撤销管理员</h2>
      <div class="admin-users__revoke">
        <el-input
          v-model="revokeStudentId"
          placeholder="输入完整学号"
          inputmode="numeric"
          :maxlength="10"
          autocomplete="off"
          class="admin-users__search"
        />
        <el-button type="danger" plain round :loading="revoking" @click="handleRevoke">
          撤销管理员
        </el-button>
      </div>
      <p class="admin-users__hint">
        撤销后该账号立即降为普通用户，失去所有管理入口与接口权限，需要重新授予才能恢复。
      </p>
    </section>

    <section class="surface-card admin-users__panel">
      <div class="admin-users__toolbar">
        <div class="admin-users__filters">
          <el-select
            v-model="schoolFilter"
            placeholder="全部学校"
            clearable
            class="admin-users__select"
            @change="load(1)"
          >
            <el-option
              v-for="item in SCHOOL_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <el-button text :loading="loading" @click="load(1)">刷新</el-button>
        </div>
      </div>

      <p v-if="errorMessage" class="admin-users__error" role="alert">{{ errorMessage }}</p>

      <div v-else-if="!items.length && !loading" class="admin-users__empty">
        <p class="admin-users__empty-title">暂无管理员账号</p>
        <p class="admin-users__empty-desc">清空学校筛选，或用上方表单按学号授予。</p>
      </div>

      <ul v-else class="admin-users__items">
        <li v-for="item in items" :key="item.id" class="admin-users__item">
          <div class="admin-users__row-main">
            <span class="admin-users__student-id tabular-nums">{{ item.studentId || item.id }}</span>
            <span class="admin-users__nickname">{{ item.nickname }}</span>
            <span class="admin-users__role" :class="`admin-users__role--${item.role.toLowerCase()}`">
              {{ item.roleLabel }}
            </span>
            <span v-if="item.schoolName" class="admin-users__school">{{ item.schoolName }}</span>
          </div>
          <div class="admin-users__row-actions">
            <span class="admin-users__user-mark">
              列表学号已脱敏，撤销请按完整学号操作
            </span>
          </div>
        </li>
      </ul>

      <div v-if="items.length < total" class="admin-users__more">
        <el-button round :loading="loading" @click="load(page + 1)">加载更多</el-button>
      </div>
    </section>
  </div>
</template>

<script setup>
/**
 * 管理员管理（/admin/users，仅 SUPER_ADMIN）
 * -------------------------------------------------
 * - 只有超级管理员可访问（路由守卫 + 侧栏显隐同一套角色模型）；
 * - 后端接口为 /admin/admins，列表只返回管理员账号且学号脱敏；
 * - 授予 / 变更 / 撤销都做二次确认，降级与撤销明确提示后果；
 * - 不能降级最后一个超管等约束以后端为准。
 */
import { onMounted, reactive, ref } from 'vue'

import {
  describeAdminUserError,
  listAdminUsers,
  revokeAdminRole,
  setAdminRole,
} from '@/api/adminUsers'
import { useAdminAccess } from '@/composables/useAdminAccess'
import { ROLE, ROLE_LABELS, ROLE_OPTIONS } from '@/constants/roles'
import { SCHOOL_OPTIONS } from '@/constants/schools'

const { checkAdminAccess } = useAdminAccess()

/** 后端 PUT 只接受管理员角色；撤销走 DELETE */
const ASSIGNABLE_ROLE_OPTIONS = ROLE_OPTIONS.filter((item) => item.value !== ROLE.USER)

/* ---------- 授予 / 变更 ---------- */

const assignFormRef = ref(null)
const assigning = ref(false)
const assignForm = reactive({
  studentId: '',
  role: ROLE.SCHOOL_ADMIN,
  schoolKey: '',
})

const ASSIGN_CONSEQUENCES = {
  [ROLE.SCHOOL_ADMIN]: '将设为学校管理员，只能管理指定学校的资源与反馈。',
  [ROLE.SUPER_ADMIN]: '将设为超级管理员，可管理全部学校及授予/撤销管理员身份。',
}

const assignRules = {
  studentId: [
    { required: true, message: '请输入学号', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (!/^\d{10}$/.test(String(value || '').trim())) {
          callback(new Error('学号应为 10 位数字'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  role: [{ required: true, message: '请选择目标角色', trigger: 'change' }],
  schoolKey: [
    {
      validator: (_rule, value, callback) => {
        if (assignForm.role === ROLE.SCHOOL_ADMIN && !value) {
          callback(new Error('学校管理员必须指定学校'))
          return
        }
        callback()
      },
      trigger: 'change',
    },
  ],
}

async function handleAssign() {
  if (assigning.value) return
  const valid = await assignFormRef.value?.validate().catch(() => false)
  if (!valid) return

  const roleLabel = ROLE_LABELS[assignForm.role]
  const consequence = ASSIGN_CONSEQUENCES[assignForm.role]
  try {
    await ElMessageBox.confirm(
      `确认将学号 ${assignForm.studentId.trim()} 设为「${roleLabel}」？\n${consequence}`,
      '确认变更角色',
      {
        confirmButtonText: '确认变更',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }

  assigning.value = true
  errorMessage.value = ''
  try {
    await setAdminRole({
      studentId: assignForm.studentId.trim(),
      role: assignForm.role,
      schoolCode: assignForm.role === ROLE.SCHOOL_ADMIN ? assignForm.schoolKey : '',
    })
    ElMessage.success('角色已更新')
    load(1)
  } catch (error) {
    errorMessage.value = describeAdminUserError(error)
  } finally {
    assigning.value = false
  }
}

/* ---------- 撤销 ---------- */

const revokeStudentId = ref('')
const revoking = ref(false)

async function handleRevoke() {
  if (revoking.value) return
  const studentId = revokeStudentId.value.trim()
  if (!/^\d{10}$/.test(studentId)) {
    errorMessage.value = '请输入 10 位完整学号'
    return
  }

  try {
    await ElMessageBox.confirm(
      `确认撤销学号 ${studentId} 的管理员身份？\n撤销后立即失去所有管理入口与接口权限，需要重新授予才能恢复。`,
      '确认撤销管理员',
      {
        confirmButtonText: '确认撤销',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }

  revoking.value = true
  errorMessage.value = ''
  try {
    await revokeAdminRole(studentId)
    ElMessage.success('已撤销管理员身份')
    revokeStudentId.value = ''
    load(1)
  } catch (error) {
    errorMessage.value = describeAdminUserError(error)
  } finally {
    revoking.value = false
  }
}

/* ---------- 列表 ---------- */

const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const loading = ref(false)
const errorMessage = ref('')
const schoolFilter = ref('')

async function load(targetPage = 1) {
  if (loading.value) return
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await listAdminUsers({
      schoolCode: schoolFilter.value,
      page: targetPage,
      pageSize,
    })
    items.value = targetPage === 1 ? result.items : [...items.value, ...result.items]
    total.value = result.total
    page.value = result.page
  } catch (error) {
    errorMessage.value = describeAdminUserError(error)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await checkAdminAccess()
  load(1)
})
</script>

<style scoped>
.admin-users {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.admin-users__panel {
  padding: var(--space-4);
}

.admin-users__heading {
  margin-bottom: var(--space-3);
}

.admin-users__roles {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.admin-users__roles li {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  font-size: 13px;
  line-height: 18px;
}

.admin-users__role-name {
  font-weight: 600;
  color: var(--color-label);
}

.admin-users__role-desc {
  color: var(--color-label-secondary);
}

.admin-users__form {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--space-3);
  align-items: start;
  max-width: 720px;
}

.admin-users__form-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: flex-end;
  /* 独占一整行，右对齐到字段右边缘；不再作为第 4 个网格项落到下一行左侧 */
  grid-column: 1 / -1;
}

.admin-users__select {
  width: 100%;
}

.admin-users__hint {
  margin-top: var(--space-2);
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.admin-users__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}

.admin-users__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.admin-users__search {
  width: 220px;
}

.admin-users__revoke {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.admin-users__error {
  margin: var(--space-2) 0;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.admin-users__empty {
  padding: var(--space-4) 0;
  text-align: center;
}

.admin-users__empty-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.admin-users__empty-desc {
  margin-top: 4px;
  font-size: 13px;
  color: var(--color-label-secondary);
}

.admin-users__items {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.admin-users__item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.admin-users__row-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.admin-users__student-id {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.admin-users__nickname,
.admin-users__school {
  font-size: 13px;
  color: var(--color-label-secondary);
}

.admin-users__role {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 17px;
  color: var(--color-label-secondary);
  background-color: var(--color-material);
}

.admin-users__role--super_admin {
  color: var(--color-accent);
}

.admin-users__role--school_admin {
  color: var(--color-warning, var(--color-accent));
}

.admin-users__row-actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.admin-users__user-mark {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.admin-users__more {
  display: flex;
  justify-content: center;
  margin-top: var(--space-3);
}
</style>
