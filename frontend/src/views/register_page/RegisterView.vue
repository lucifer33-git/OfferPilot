<template>
  <div class="register">
    <main class="register__panel">
      <header class="register__header">
        <img class="register__logo" src="@/assets/imgs/logo.png" alt="" />
        <p class="register__brand">OfferPilot</p>
        <h1 class="text-title-1 register__title">学号注册</h1>
        <p class="register__description">
          公测期间凭上海财经大学学号直接注册，无需短信验证码。注册成功后将自动登录。
        </p>
        <div class="register__quota" aria-live="polite">
          <p v-if="status?.unlimited">本轮名额不限量</p>
          <p v-else-if="status">
            剩余名额 {{ status.seatsRemaining }} / {{ status.seatLimit }}（已报名 {{ status.registeredUsers }} 人）
          </p>
          <p v-else>本轮名额上限 {{ DEFAULT_SEAT_LIMIT }}（实时剩余名额暂不可用）</p>
          <p v-if="seatsFull" class="register__quota-full" role="alert">
            名额已满：本轮 {{ status.seatLimit }} 个名额已全部用完，请留意后续开放通知。
          </p>
          <p v-if="registrationClosed" class="register__quota-closed" role="alert">
            暂未开放：公测注册尚未开放，请留意后续通知。
          </p>
        </div>
      </header>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        :disabled="registrationClosed"
        @submit.prevent="handleSubmit"
      >
        <el-form-item label="学号" prop="studentId" :error="studentIdError">
          <el-input
            v-model="form.studentId"
            placeholder="4 位年份 + 6 位编号，如 2025111191"
            autocomplete="username"
            inputmode="numeric"
            :maxlength="STUDENT_ID_LENGTH"
            @input="studentIdTouched = true"
          />
          <!-- 即时校验提示：未输完只提示位数，格式错误由 el-form-item 展示 -->
          <p v-if="!studentIdError" class="register__hint">
            {{ studentIdFeedback?.message || `格式：4 位年份 + 6 位编号，共 10 位（如 2025111191）` }}
          </p>
        </el-form-item>

        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            placeholder="8–64 位，包含字母和数字"
            autocomplete="new-password"
          />
        </el-form-item>

        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            type="password"
            show-password
            placeholder="请再次输入密码"
            autocomplete="new-password"
          />
        </el-form-item>

        <el-form-item label="邀请码" prop="inviteCode" required>
          <el-input
            v-model="form.inviteCode"
            placeholder="本次公测必须填写邀请码"
            autocomplete="off"
          />
          <p class="register__field-hint">邀请码由公测邀请人提供，没有邀请码无法完成注册。</p>
        </el-form-item>

        <el-form-item label="昵称（可选）" prop="nickname">
          <el-input
            v-model="form.nickname"
            placeholder="不填将自动生成"
            autocomplete="nickname"
            :maxlength="NICKNAME_MAX_LENGTH"
          />
        </el-form-item>

        <el-form-item prop="agreeTerms">
          <el-checkbox v-model="form.agreeTerms">
            我已阅读并同意《用户协议与隐私政策》
          </el-checkbox>
        </el-form-item>

        <p v-if="errorMessage" class="register__error" role="alert">{{ errorMessage }}</p>

        <el-button
          class="register__submit"
          type="primary"
          round
          native-type="submit"
          :loading="submitting"
          :disabled="registrationClosed"
        >
          注册并登录
        </el-button>
      </el-form>

      <footer class="register__footer">
        <RouterLink class="register__link" :to="loginTarget">已有账号？返回登录</RouterLink>
        <RouterLink class="register__link" :to="{ name: 'home' }">返回首页</RouterLink>
      </footer>
    </main>
  </div>
</template>

<script setup>
/**
 * 公测学号注册（独立路由，不套 AppShell）
 * -------------------------------------------------
 * - 学号正则来自 constants/register.js（可用 VITE_STUDENT_ID_PATTERN 配置），不写死位数；
 * - 错误按后端错误码逐类提示：密码策略 / 学号格式 / 已注册或不在名单 / 通道未开放；
 * - 注册接口返回 tokens 时直接写入会话并回跳，否则跳登录页带提示。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { registerWithStudentId } from '@/api/auth'
import { DEFAULT_SEAT_LIMIT, getRegistrationStatus } from '@/api/registrationStatus'
import { setSession } from '@/composables/useAuth'
import {
  NICKNAME_MAX_LENGTH,
  NICKNAME_MIN_LENGTH,
  STUDENT_ID_HINT,
  STUDENT_ID_LENGTH,
  STUDENT_ID_REGEX,
  describeRegisterError,
  isValidPassword,
} from '@/constants/register'
import { resolveRedirect } from '@/utils/redirect'

const route = useRoute()
const router = useRouter()

const formRef = ref(null)
const submitting = ref(false)
const errorMessage = ref('')

const form = reactive({
  studentId: '',
  password: '',
  confirmPassword: '',
  inviteCode: '',
  nickname: '',
  agreeTerms: false,
})

/** 报名状态来自 `/auth/registration-status`；邀请码本次公测固定必填 */
const status = ref(null)
const registrationClosed = computed(() => Boolean(status.value && !status.value.registrationOpen))
const seatsFull = computed(
  () => Boolean(status.value && !status.value.unlimited && status.value.seatsRemaining === 0),
)

async function loadRegistrationStatus() {
  try {
    status.value = await getRegistrationStatus()
  } catch {
    // 接口失败不阻塞注册：名额区块回落「实时剩余名额暂不可用」
    status.value = null
  }
}

onMounted(loadRegistrationStatus)

/** 学号：4 位年份 + 6 位编号，共 10 位；即时校验，不在输入过程中报红 */
const studentIdTouched = ref(false)
const studentIdFeedback = computed(() => {
  const value = String(form.studentId || '').trim()
  if (!value) return { error: false, message: '' }
  if (!/^\d+$/.test(value)) return { error: true, message: '学号只能包含数字' }
  if (value.length < STUDENT_ID_LENGTH) {
    return { error: false, message: `还差 ${STUDENT_ID_LENGTH - value.length} 位数字` }
  }
  if (!STUDENT_ID_REGEX.test(value)) return { error: true, message: STUDENT_ID_HINT }
  return { error: false, message: '' }
})
const studentIdError = computed(() => {
  if (!studentIdTouched.value) return ''
  const value = String(form.studentId || '').trim()
  if (!value) return '请输入学号'
  return studentIdFeedback.value.error ? studentIdFeedback.value.message : ''
})

/** 失败时保留用户输入，仅展示可读原因 */
const rules = {
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (!isValidPassword(value, form.studentId.trim())) {
          callback(new Error('密码需 8–64 位，且同时包含字母和数字，且不能与学号相同'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== form.password) {
          callback(new Error('两次输入的密码不一致'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  inviteCode: [{ required: true, message: '请输入邀请码', trigger: 'blur' }],
  nickname: [
    {
      validator: (_rule, value, callback) => {
        const text = String(value || '').trim()
        if (!text) {
          callback()
          return
        }
        if (text.length < NICKNAME_MIN_LENGTH || text.length > NICKNAME_MAX_LENGTH) {
          callback(new Error(`昵称为 ${NICKNAME_MIN_LENGTH}–${NICKNAME_MAX_LENGTH} 个字符`))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  agreeTerms: [
    {
      validator: (_rule, value, callback) => {
        if (!value) {
          callback(new Error('请先阅读并同意《用户协议与隐私政策》'))
          return
        }
        callback()
      },
      trigger: 'change',
    },
  ],
}

/** 回跳地址：注册页透传的 redirect 优先 */
const loginTarget = {
  name: 'login',
  query: route.query.redirect ? { redirect: route.query.redirect } : {},
}

async function handleSubmit() {
  if (submitting.value || registrationClosed.value) return
  errorMessage.value = ''

  // 学号采用即时校验：未填 / 格式不对时由字段本身提示，不再叠加顶部错误
  studentIdTouched.value = true
  if (studentIdError.value) return

  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    const result = await registerWithStudentId({
      studentId: form.studentId,
      password: form.password,
      nickname: form.nickname,
      inviteCode: form.inviteCode,
    })

    if (result.code !== 0 || !result.data) {
      errorMessage.value = describeRegisterError(result)
      return
    }

    setSession(
      result.data.token,
      result.data.user,
      result.data.refreshToken,
      result.data.expiresIn,
    )
    ElMessage.success('注册成功，已自动登录')
    await router.push(resolveRedirect(route.query.redirect))
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.register {
  position: relative;
  display: flex;
  justify-content: center;
  min-height: 100vh;
  min-height: 100dvh;
  padding: var(--space-4);
  overflow-x: hidden;
  overflow-y: auto;
  /* 与登录页一致：扁平背景，材质只用于浮层 */
  background-color: var(--color-bg);
}

.register__panel {
  position: relative;
  margin: auto;
  width: 100%;
  max-width: 420px;
  padding: var(--space-5);
  border-radius: var(--radius-sheet);
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
  box-shadow: var(--shadow-2);
}

.register__header {
  margin-bottom: var(--space-5);
  text-align: center;
}

.register__logo {
  width: 44px;
  height: 44px;
  object-fit: contain;
}

.register__brand {
  margin-top: var(--space-2);
  font-size: 13px;
  line-height: 18px;
  letter-spacing: 0.02em;
  color: var(--color-label-tertiary);
}

.register__title {
  margin-top: var(--space-3);
  color: var(--color-label);
}

.register__description {
  margin-top: var(--space-2);
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.register__field-hint {
  margin-top: 4px;
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.register__quota {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-accent);
}

.register__quota-full {
  color: var(--color-danger);
  font-weight: 600;
}

.register__quota-closed {
  color: var(--color-label-secondary);
  font-weight: 600;
}

.register__submit {
  width: 100%;
  margin-top: var(--space-2);
}

.register__error {
  margin: var(--space-1) 0 var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.register__hint {
  margin-top: 4px;
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.register__footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
  margin-top: var(--space-5);
}

.register__link {
  font-size: 13px;
  color: var(--color-label-secondary);
}

.register__link:hover {
  color: var(--color-accent);
}

@media (max-width: 767px) {
  .register__panel {
    padding: var(--space-4);
    border-radius: var(--radius-card);
  }
}
</style>
