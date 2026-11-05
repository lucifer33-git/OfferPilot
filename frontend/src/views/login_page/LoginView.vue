<template>
  <div class="login">
    <!-- 氛围背景：静态渐变 + 两处低饱和光晕，不做轮播/视频 -->
    <div class="login__atmosphere" aria-hidden="true">
      <span class="login__glow login__glow--accent" />
      <span class="login__glow login__glow--soft" />
    </div>

    <main class="login__panel">
      <header class="login__header">
        <img class="login__logo" src="@/assets/imgs/logo.png" alt="" />
        <p class="login__brand">OfferPilot</p>
        <h1 class="text-title-1 login__title">登录</h1>
        <p class="login__description">
          访客可以浏览全部页面；登录后可执行提交、保存、生成报告等操作。
        </p>
        <el-tag class="login__benefit" effect="plain" round>
          上财学生专属 · 注册即享免费额度
        </el-tag>
      </header>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        @submit.prevent="handleSubmit"
      >
        <el-form-item label="手机号 / 账号" prop="account">
          <el-input v-model="form.account" placeholder="请输入手机号或账号" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            placeholder="请输入密码"
            autocomplete="current-password"
          />
        </el-form-item>

        <p v-if="errorMessage" class="login__error" role="alert">{{ errorMessage }}</p>

        <el-button
          class="login__submit"
          type="primary"
          round
          native-type="submit"
          :loading="submitting"
        >
          登录
        </el-button>
      </el-form>

      <!-- DEV ONLY：演示入口按需加载，生产构建中被静态剔除 -->
      <component :is="DemoAccountEntry" v-if="DemoAccountEntry" @fill="fillDemoAccount" />

      <footer class="login__footer">
        <RouterLink class="login__link" :to="{ name: 'home' }">返回首页</RouterLink>
        <RouterLink class="login__link" :to="{ name: 'join-us' }">加入我们</RouterLink>
      </footer>
    </main>
  </div>
</template>

<script setup>
/**
 * 登录页（规划文档 §4.6 P-01）
 * 独立整屏页面；访客可访问，登录后按 redirect 回跳；真实接口未接入。
 */
import { defineAsyncComponent, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { loginWithPassword } from '@/api/auth'
import { setSession } from '@/composables/useAuth'

const formRef = ref(null)
const route = useRoute()
const router = useRouter()

/** 演示账号入口只在开发模式加载；生产构建时该分支会被静态剔除 */
const DemoAccountEntry = import.meta.env.DEV
  ? defineAsyncComponent(() => import('@/components/dev/DemoAccountEntry.vue'))
  : null

const form = reactive({
  account: '',
  password: '',
})

/** 提交过程中的加载态，避免重复点击 */
const submitting = ref(false)
/** 接口返回的失败信息 */
const errorMessage = ref('')

// 仅基础必填校验；账号规则以后端契约为准
const rules = {
  account: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

/** 只接受站内路径，避免开放重定向 */
function resolveRedirect(rawRedirect) {
  if (typeof rawRedirect !== 'string') return '/'
  if (!rawRedirect.startsWith('/') || rawRedirect.startsWith('//')) return '/'
  // 回跳目标指向登录页时视为未提供，避免登录成功后又停在登录页
  if (rawRedirect.startsWith('/login')) return '/'
  return rawRedirect
}

/**
 * 提交登录。
 * 成功后写入本地会话并回跳；接口层返回非 0 时只展示错误，不影响当前浏览。
 */
async function handleSubmit() {
  if (submitting.value) return
  errorMessage.value = ''

  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    const result = await loginWithPassword({ account: form.account.trim(), password: form.password })

    if (result.code !== 0 || !result.data) {
      errorMessage.value = result.message || '登录失败，请稍后重试'
      return
    }

    setSession(result.data.token, result.data.user)
    ElMessage.success('登录成功')
    await router.push(resolveRedirect(route.query.redirect))
  } finally {
    submitting.value = false
  }
}

/** 填入演示账号（DEV ONLY）：凭据由 DemoAccountEntry 从 mocks/demoAuth 读取后传入 */
function fillDemoAccount({ account, password }) {
  form.account = account
  form.password = password
  errorMessage.value = ''
}
</script>

<style scoped>
.login {
  position: relative;
  display: flex;
  justify-content: center;
  min-height: 100vh;
  min-height: 100dvh;
  padding: var(--space-4);
  /* 内容高于视口时允许纵向滚动，避免演示入口/页脚被裁切 */
  overflow-x: hidden;
  overflow-y: auto;
  background-color: var(--color-bg);
}

/* 氛围背景：低于内容的装饰层，不参与交互 */
.login__atmosphere {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.login__glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.5;
}

.login__glow--accent {
  top: -120px;
  right: -80px;
  width: 480px;
  height: 480px;
  background-color: color-mix(in srgb, var(--color-accent) 32%, transparent);
}

.login__glow--soft {
  bottom: -160px;
  left: -100px;
  width: 520px;
  height: 520px;
  background-color: color-mix(in srgb, var(--color-label) 16%, transparent);
}

/* 420px 居中浮层：24px 圆角 + 材质 + 轻阴影 */
.login__panel {
  position: relative;
  /* auto 外边距实现"可滚动时安全居中"：空间不足时自动退化为顶部对齐 */
  margin: auto;
  width: 100%;
  max-width: 420px;
  padding: var(--space-5);
  border-radius: var(--radius-sheet);
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
  box-shadow: var(--shadow-2);
}

.login__header {
  margin-bottom: var(--space-5);
  text-align: center;
}

.login__logo {
  width: 44px;
  height: 44px;
  object-fit: contain;
}

.login__brand {
  margin-top: var(--space-2);
  font-size: 13px;
  line-height: 18px;
  letter-spacing: 0.02em;
  color: var(--color-label-tertiary);
}

.login__title {
  margin-top: var(--space-3);
  color: var(--color-label);
}

.login__description {
  margin-top: var(--space-2);
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

/* 上财专属免费额度：仅提示权益，不展示具体次数 */
.login__benefit {
  margin-top: var(--space-2);
}

.login__submit {
  width: 100%;
  margin-top: var(--space-3);
}

/* 接口失败提示：只展示文案，不用 Element Plus 的错误态输入框 */
.login__error {
  margin-top: var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.login__footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
  margin-top: var(--space-5);
  padding-top: var(--space-3);
  border-top: 1px solid var(--color-separator);
}

.login__link {
  font-size: 13px;
  color: var(--color-label-secondary);
}

.login__link:hover {
  color: var(--color-accent);
}

@media (max-width: 767px) {
  .login__panel {
    padding: var(--space-4);
    border-radius: var(--radius-card);
  }
}
</style>
