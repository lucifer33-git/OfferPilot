<template>
  <section class="surface-card panel">
    <SectionHeader
      title="账号安全"
      description="修改密码后需要重新登录，其他设备上的登录会话也会一并失效。"
    />

    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-position="top"
      @submit.prevent="handleSubmit"
    >
      <div class="panel__form-row">
        <el-form-item label="当前密码" prop="oldPassword">
          <el-input
            v-model="form.oldPassword"
            type="password"
            show-password
            autocomplete="current-password"
            placeholder="请输入当前密码"
          />
        </el-form-item>
        <el-form-item label="新密码" prop="newPassword">
          <el-input
            v-model="form.newPassword"
            type="password"
            show-password
            autocomplete="new-password"
            :placeholder="newPasswordPlaceholder"
          />
        </el-form-item>
        <el-form-item label="确认新密码" prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            type="password"
            show-password
            autocomplete="new-password"
            placeholder="请再次输入新密码"
          />
        </el-form-item>
      </div>
    </el-form>

    <p v-if="errorMessage" class="panel__error" role="alert">{{ errorMessage }}</p>

    <div class="panel__actions">
      <span class="panel__hint">{{ PASSWORD_HINT }}</span>
      <el-button type="primary" :loading="submitting" :disabled="locked" @click="handleSubmit">
        {{ locked ? '已临时锁定' : '修改密码' }}
      </el-button>
    </div>
  </section>
</template>

<script setup>
/**
 * 个人中心 · 账号安全（修改密码）
 * -------------------------------------------------
 * 与资料表单同一层级的独立区块，不新开页面：
 * - 走 `PUT /api/v1/users/me/password`，请求体只含 old_password / new_password；
 * - 前端先校验「两次一致」「8–64 位且含字母和数字」，与注册页复用同一规则；
 * - 原密码错误（30017）、新旧相同（30018）、强度不足（30004）分别给出不同文案；
 * - 成功后清本地令牌并跳登录页（后端会吊销全部会话）。
 */
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import SectionHeader from '@/components/common/SectionHeader.vue'
import {
  PASSWORD_LOCKED_CODE,
  PASSWORD_SAME_AS_OLD_MESSAGE,
  changeMyPassword,
  describePasswordError,
} from '@/api/account'
import { clearToken } from '@/composables/useAuth'
import { useAuthGuard } from '@/composables/useAuthGuard'
import {
  PASSWORD_HINT,
  PASSWORD_MAX_LENGTH,
  PASSWORD_MIN_LENGTH,
  isValidPassword,
} from '@/constants/register'

const router = useRouter()
const { requireAuth } = useAuthGuard()

const formRef = ref(null)
const submitting = ref(false)
const errorMessage = ref('')
// 连续输错被后端锁定（429/20010）后禁用提交，避免继续撞锁
const locked = ref(false)

const form = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
})

const newPasswordPlaceholder = computed(
  () => `${PASSWORD_MIN_LENGTH}–${PASSWORD_MAX_LENGTH} 位，包含字母和数字`,
)

/** 校验口径与注册页保持一致；新旧相同单独提示，避免只报「不合规」 */
const rules = {
  oldPassword: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (!isValidPassword(value)) {
          callback(new Error(PASSWORD_HINT))
          return
        }
        if (value === form.oldPassword) {
          callback(new Error(PASSWORD_SAME_AS_OLD_MESSAGE))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== form.newPassword) {
          callback(new Error('两次输入的新密码不一致'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

function handleSubmit() {
  requireAuth(submit)
}

async function submit() {
  if (submitting.value) return
  errorMessage.value = ''

  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    await changeMyPassword({
      oldPassword: form.oldPassword,
      newPassword: form.newPassword,
    })
    ElMessage.success('密码已修改，请重新登录')
    clearToken()
    form.oldPassword = ''
    form.newPassword = ''
    form.confirmPassword = ''
    await router.replace({ name: 'login' })
  } catch (error) {
    // 失败保留输入，只展示可读原因；锁定后不再允许重复提交
    errorMessage.value = describePasswordError(error)
    if (error?.code === PASSWORD_LOCKED_CODE) locked.value = true
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.panel {
  padding: var(--space-4);
}

.panel__form-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-3);
}

.panel__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
}

.panel__hint {
  margin-right: auto;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.panel__error {
  margin: 0 0 var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

@media (max-width: 991px) {
  .panel__form-row {
    grid-template-columns: 1fr;
  }
}
</style>
