<template>
  <div class="register">
    <main class="register__panel">
      <header class="register__header">
        <img class="register__logo" src="@/assets/imgs/logo.png" alt="" />
        <p class="register__brand">OfferPilot</p>
        <h1 class="text-title-1 register__title">学号注册</h1>
        <p class="register__description">
          凭邀请码注册，学校由邀请码决定（上海财经大学 / 北京邮电大学 / 武汉理工大学）。无需短信验证码，注册成功后将自动登录。
        </p>
        <div class="register__quota" aria-live="polite">
          <p v-if="status?.unlimited">全部学校名额不限量</p>
          <p v-else-if="status">
            全部学校合计：剩余 {{ status.seatsRemaining }} / {{ status.seatLimit }}（已报名 {{ status.registeredUsers }} 人）
          </p>
          <p v-else>名额上限 {{ DEFAULT_SEAT_LIMIT }}（实时剩余名额暂不可用）</p>
          <p v-if="seatsFull" class="register__quota-full" role="alert">
            本轮公测名额已满：全部学校 {{ status.seatLimit }} 个名额已全部用完，请留意后续开放通知。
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
        <el-form-item label="邀请码" prop="inviteCode" required>
          <el-input
            v-model="form.inviteCode"
            placeholder="请输入邀请码"
            autocomplete="off"
          />
          <p class="register__field-hint">邀请码决定注册学校，并对应本校独立名额。</p>
          <div v-if="inviteLookupState !== 'idle'" class="register__school" aria-live="polite">
            <template v-if="inviteLookupState === 'loading'">
              <span class="register__school-name">正在识别邀请码…</span>
            </template>
            <template v-else-if="schoolName">
              <span class="register__school-name">{{ schoolName }}</span>
              <span v-if="schoolQuotaText" class="register__school-quota">{{ schoolQuotaText }}</span>
              <span v-if="inviteLookup?.viaDefault" class="register__school-hint">
                无学校前缀的邀请码按默认学校识别
              </span>
            </template>
            <span
              v-if="inviteFailure"
              class="register__school-error"
              :class="{ 'is-blocking': inviteBlocked }"
            >
              {{ inviteFailure }}
            </span>
          </div>
        </el-form-item>

        <el-form-item label="学号" prop="studentId" :error="studentIdError">
          <el-input
            v-model="form.studentId"
            :placeholder="studentIdPlaceholder"
            autocomplete="username"
            inputmode="numeric"
            :maxlength="studentRule.length"
            @input="studentIdTouched = true"
          />
          <!-- 即时校验提示：未输完只提示位数，格式错误由 el-form-item 展示 -->
          <p v-if="!studentIdError" class="register__hint">
            {{ studentIdFeedback?.message || studentRuleHint }}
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
          :disabled="registrationClosed || inviteBlocked"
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
 * - 学校由邀请码决定：邀请码校验成功后展示对应学校与本校剩余名额；
 * - 学号规则按学校切换（constants/schools.js），只做即时提示，最终以后端校验为准；
 * - 错误按后端错误码逐类提示：密码策略 / 学号格式 / 邀请码无效 / 邀请码停用 / 本校名额已满；
 * - 注册接口返回 tokens 时直接写入会话并回跳，否则跳登录页带提示。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { registerWithStudentId } from '@/api/auth'
import {
  DEFAULT_SEAT_LIMIT,
  getRegistrationStatus,
  resolveInviteSchool,
} from '@/api/registrationStatus'
import { setSession } from '@/composables/useAuth'
import { getStudentIdRule, validateStudentId } from '@/constants/schools'
import {
  NICKNAME_MAX_LENGTH,
  NICKNAME_MIN_LENGTH,
  SCHOOL_SEATS_FULL_MESSAGE,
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

/** loading：状态接口请求中 / ready：已拿到名额 / error：接口失败 */
const statusState = ref('loading')

async function loadRegistrationStatus() {
  statusState.value = 'loading'
  try {
    status.value = await getRegistrationStatus()
    statusState.value = status.value ? 'ready' : 'error'
  } catch {
    // 接口失败不阻塞注册：名额区块回落「实时剩余名额暂不可用」
    status.value = null
    statusState.value = 'error'
  }
}

onMounted(loadRegistrationStatus)

/* ---------- 邀请码 → 学校 + 本校名额（来自公开报名状态） ---------- */

/** 前缀匹配使用 registration-status 下发的 invite_code_prefix，不靠学号猜学校 */
const inviteLookup = computed(() => resolveInviteSchool(form.inviteCode, status.value))
const schoolKey = computed(() => inviteLookup.value?.key || '')
const schoolName = computed(() => inviteLookup.value?.name || '')

/** idle：未填写 / loading：状态加载中 / ready：已识别 / error：无法识别或状态不可用 */
const inviteLookupState = computed(() => {
  const code = String(form.inviteCode || '').trim()
  if (!code) return 'idle'
  if (statusState.value === 'loading') return 'loading'
  if (!inviteLookup.value) return 'error'
  return 'ready'
})

const inviteFailure = computed(() => {
  if (inviteLookupState.value === 'idle' || inviteLookupState.value === 'loading') return ''
  if (!inviteLookup.value) {
    return statusState.value === 'error'
      ? '实时名额暂不可用，仍可提交，最终以后端校验为准'
      : '未能识别该邀请码对应的学校，请核对后重试'
  }
  if (inviteLookup.value.full) return SCHOOL_SEATS_FULL_MESSAGE
  return ''
})

const schoolQuotaText = computed(() => {
  const quota = inviteLookup.value
  if (!quota) return ''
  if (quota.unlimited) return '名额不限量'
  if (quota.seatsRemaining != null && quota.seatLimit != null) {
    return `剩余 ${quota.seatsRemaining} / ${quota.seatLimit}`
  }
  if (quota.seatsRemaining != null) return `剩余 ${quota.seatsRemaining}`
  return ''
})

/** 只有明确「本校名额已满」才阻止提交；无效 / 停用以后端判定 */
const inviteBlocked = computed(() => Boolean(inviteLookup.value?.full))

/* ---------- 学号：按邀请码对应的学校即时校验 ---------- */

const studentIdTouched = ref(false)
const studentRule = computed(() => getStudentIdRule(schoolKey.value))
const studentIdPlaceholder = computed(() => `如 ${studentRule.value.example}`)
const studentRuleHint = computed(() => {
  const suffix = schoolName.value ? '' : '；学校以邀请码校验结果为准'
  return `格式：${studentRule.value.ruleText}（如 ${studentRule.value.example}）${suffix}`
})

const studentIdFeedback = computed(() => {
  const result = validateStudentId(schoolKey.value, form.studentId)
  return {
    error: result.state === 'digits' || result.state === 'invalid',
    message: result.message,
  }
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

  // 邀请码明确停用 / 本校名额已满时不提交；网络异常仍允许提交，以后端为准
  if (inviteBlocked.value) {
    errorMessage.value = inviteFailure.value
    return
  }

  // 学号采用即时校验：未填 / 格式不对时由字段本身提示，不再叠加顶部错误。
  // 先整体校验一次，让邀请码 / 密码 / 协议的错误与学号错误同时可见，避免逐字段“挤牙膏”。
  studentIdTouched.value = true
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid || studentIdError.value) return

  submitting.value = true
  try {
    const result = await registerWithStudentId({
      studentId: form.studentId.trim(),
      password: form.password,
      nickname: form.nickname,
      inviteCode: form.inviteCode.trim(),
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

/* 邀请码校验结果：学校名 + 本校剩余名额 */
.register__school {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 10px;
  margin-top: 6px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
  font-size: 13px;
  line-height: 18px;
}

.register__school-name {
  font-weight: 600;
  color: var(--color-label);
}

.register__school-quota {
  color: var(--color-accent);
}

.register__school-hint {
  width: 100%;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.register__school-error {
  width: 100%;
  color: var(--color-label-secondary);
}

.register__school-error.is-blocking {
  color: var(--color-danger);
  font-weight: 600;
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
