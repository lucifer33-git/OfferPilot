<template>
  <div class="page page--editorial platform-ai">
    <PageTitle
      eyebrow="Admin · 平台算力"
      title="平台算力"
      description="配置学校统一的 AI 网关与每日预算，查看调用用量。仅超级管理员可见，权限与白名单最终由后端校验。"
    />

    <!-- 当前状态 -->
    <section class="surface-card platform-ai__panel">
      <div class="platform-ai__panel-head">
        <h2 class="text-title-2">当前状态</h2>
        <div class="platform-ai__head-actions">
          <span class="platform-ai__status" :class="statusClass">{{ statusLabel }}</span>
          <el-button text :loading="loadingConfig" @click="loadConfig">刷新</el-button>
        </div>
      </div>

      <p v-if="configError" class="platform-ai__error" role="alert">{{ configError }}</p>
      <p v-else-if="!config.available" class="platform-ai__notice">
        服务端尚未配置加密密钥（AI_CONFIG_ENCRYPTION_KEY），读取或保存密钥会失败。
      </p>

      <dl class="platform-ai__status-grid">
        <div class="platform-ai__status-item">
          <dt>服务商</dt>
          <dd>{{ config.provider || '—' }}</dd>
        </div>
        <div class="platform-ai__status-item">
          <dt>模型名</dt>
          <dd>{{ config.modelName || '—' }}</dd>
        </div>
        <div class="platform-ai__status-item platform-ai__status-item--wide">
          <dt>接口地址</dt>
          <dd class="platform-ai__mono">{{ config.baseUrl || '—' }}</dd>
        </div>
        <div class="platform-ai__status-item">
          <dt>密钥</dt>
          <dd class="platform-ai__mono">{{ keyDisplay }}</dd>
        </div>
        <div class="platform-ai__status-item">
          <dt>最后修改人</dt>
          <dd>{{ config.updatedByStudentId || '—' }}</dd>
        </div>
        <div class="platform-ai__status-item">
          <dt>最后修改时间</dt>
          <dd class="tabular-nums">{{ formatDateTime(config.updatedAt) }}</dd>
        </div>
      </dl>
    </section>

    <!-- 编辑配置 -->
    <section class="surface-card platform-ai__panel">
      <h2 class="text-title-2 platform-ai__heading">编辑配置</h2>
      <p class="platform-ai__hint">
        只提交发生变化的字段；切换服务商且不填写地址与模型时，后端会使用该服务商的预设值。
      </p>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="platform-ai__form"
        @submit.prevent="handleSave"
      >
        <el-form-item label="服务商" prop="provider">
          <el-autocomplete
            v-model="form.provider"
            :fetch-suggestions="queryProviders"
            placeholder="如 deepseek，可自由填写"
            clearable
            class="platform-ai__control"
          />
        </el-form-item>
        <el-form-item label="模型名" prop="modelName">
          <el-input
            v-model="form.modelName"
            placeholder="如 deepseek-chat，留空使用服务商预设"
            autocomplete="off"
            class="platform-ai__control"
          />
        </el-form-item>
        <el-form-item label="接口地址 base_url" prop="baseUrl" class="platform-ai__field--wide">
          <el-input
            v-model="form.baseUrl"
            placeholder="https://api.example.com/v1"
            autocomplete="off"
            class="platform-ai__control"
          />
        </el-form-item>
        <el-form-item
          label="API Key（留空表示不修改）"
          prop="apiKey"
          class="platform-ai__field--wide"
        >
          <el-input
            v-model="form.apiKey"
            type="password"
            show-password
            autocomplete="new-password"
            placeholder="输入新密钥会覆盖已有密钥；留空保持原值"
            class="platform-ai__control"
          />
        </el-form-item>
      </el-form>

      <p v-if="saveError" class="platform-ai__error" role="alert">{{ saveError }}</p>

      <div class="platform-ai__actions">
        <el-button
          type="primary"
          round
          :loading="busy && activeAction === 'save'"
          :disabled="busy || !hasChanges"
          @click="handleSave"
        >
          保存配置
        </el-button>
        <el-button
          round
          :type="isActive ? 'danger' : 'primary'"
          :plain="isActive"
          :loading="busy && activeAction === 'toggle'"
          :disabled="busy"
          @click="handleToggleStatus"
        >
          {{ toggleLabel }}
        </el-button>
      </div>
      <p class="platform-ai__hint">
        停用后平台算力立即不可用；未配置个人密钥的用户会退回「未配置模型」状态，助手不可用，报告与学习规划降级为模板。
      </p>
    </section>

    <!-- 连通性测试 -->
    <section class="surface-card platform-ai__panel">
      <div class="platform-ai__panel-head">
        <h2 class="text-title-2">连通性测试</h2>
        <el-button
          round
          :loading="busy && activeAction === 'test'"
          :disabled="busy"
          @click="handleTest"
        >
          开始测试
        </el-button>
      </div>

      <p v-if="testError" class="platform-ai__error" role="alert">{{ testError }}</p>

      <div v-else-if="testResult" class="platform-ai__test">
        <span
          class="platform-ai__badge"
          :class="testResult.ok ? 'platform-ai__badge--ok' : 'platform-ai__badge--fail'"
        >
          {{ testResult.ok ? '连接成功' : '连接失败' }}
        </span>
        <span class="platform-ai__test-meta tabular-nums">耗时 {{ testResult.latencyMs }} ms</span>
        <span v-if="testResult.provider" class="platform-ai__test-meta">
          服务商 {{ testResult.provider }}
        </span>
        <span v-if="testResult.modelName" class="platform-ai__test-meta">
          模型 {{ testResult.modelName }}
        </span>
        <span v-if="testResult.upstreamStatus != null" class="platform-ai__test-meta tabular-nums">
          上游 HTTP {{ testResult.upstreamStatus }}
        </span>
        <p v-if="!testResult.ok" class="platform-ai__test-reason">{{ testFailureText }}</p>
      </div>

      <p v-else class="platform-ai__hint">
        使用已保存的配置发送一次最小请求；结果只包含状态与耗时，不展示上游响应内容。
      </p>
    </section>

    <!-- 用量 -->
    <section class="surface-card platform-ai__panel">
      <div class="platform-ai__panel-head">
        <h2 class="text-title-2">用量统计</h2>
        <div class="platform-ai__head-actions">
          <el-select v-model="top" class="platform-ai__top-select" @change="loadUsage">
            <el-option
              v-for="item in TOP_OPTIONS"
              :key="item"
              :label="`Top ${item}`"
              :value="item"
            />
          </el-select>
          <el-button text :loading="loadingUsage" @click="loadUsage">刷新</el-button>
        </div>
      </div>

      <p v-if="usageError" class="platform-ai__error" role="alert">{{ usageError }}</p>

      <div class="platform-ai__metrics">
        <div class="platform-ai__metric">
          <p class="platform-ai__metric-label">累计调用</p>
          <p class="platform-ai__metric-value tabular-nums">
            {{ formatCount(usage.global.callCount) }}
          </p>
        </div>
        <div class="platform-ai__metric">
          <p class="platform-ai__metric-label">累计 Token</p>
          <p class="platform-ai__metric-value tabular-nums">
            {{ formatCount(usage.global.tokenCount) }}
          </p>
        </div>
        <div class="platform-ai__metric">
          <p class="platform-ai__metric-label">
            今日调用
            <span v-if="usage.today.date" class="platform-ai__metric-date">{{
              usage.today.date
            }}</span>
          </p>
          <p class="platform-ai__metric-value tabular-nums">
            {{ formatCount(usage.today.callCount) }}
          </p>
        </div>
        <div class="platform-ai__metric">
          <p class="platform-ai__metric-label">今日 Token</p>
          <p class="platform-ai__metric-value tabular-nums">
            {{ formatCount(usage.today.tokenCount) }}
          </p>
        </div>
        <div class="platform-ai__metric">
          <p class="platform-ai__metric-label">每日调用预算</p>
          <p class="platform-ai__metric-value tabular-nums">
            {{ formatLimit(usage.limits.dailyCallLimit) }}
          </p>
        </div>
        <div class="platform-ai__metric">
          <p class="platform-ai__metric-label">每日 Token 预算</p>
          <p class="platform-ai__metric-value tabular-nums">
            {{ formatLimit(usage.limits.dailyTokenLimit) }}
          </p>
        </div>
      </div>

      <p class="platform-ai__hint">
        个人每日上限：调用 {{ formatLimit(usage.limits.userDailyCallLimit) }} 次 · Token
        {{ formatLimit(usage.limits.userDailyTokenLimit) }}。预算为 0 表示不限。
      </p>

      <h3 class="platform-ai__subheading">Top {{ top }} 用户</h3>

      <p v-if="loadingUsage && !usage.topUsers.length" class="platform-ai__hint">正在加载用量…</p>
      <p v-else-if="!usage.topUsers.length" class="platform-ai__hint">今日暂无平台调用记录。</p>
      <ul v-else class="platform-ai__users">
        <li
          v-for="(user, index) in usage.topUsers"
          :key="user.userId || index"
          class="platform-ai__user"
        >
          <span class="platform-ai__rank tabular-nums">{{ index + 1 }}</span>
          <span class="platform-ai__student">{{ userLabel(user) }}</span>
          <span class="platform-ai__user-metric tabular-nums"
            >调用 {{ formatCount(user.callCount) }}</span
          >
          <span class="platform-ai__user-metric tabular-nums"
            >Token {{ formatCount(user.tokenCount) }}</span
          >
        </li>
      </ul>
    </section>
  </div>
</template>

<script setup>
/**
 * 平台算力控制台（/admin/platform-ai，仅 SUPER_ADMIN）
 * -------------------------------------------------
 * - 入口与路由统一使用 requiresRole: SUPER_ADMIN，SCHOOL_ADMIN 直达由路由守卫回首页；
 * - 状态区只展示 key_hint（后四位），任何情况下都不展示明文密钥；
 * - 编辑区只提交变化字段，api_key 留空表示不修改；
 * - 停用/启用二次确认，停用说明会明确用户侧影响；
 * - 连通性测试按 error_kind 给文案，不展示上游响应原文；
 * - 用量与 Top 用户直接消费接口数字，不做估算。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'

import PageTitle from '@/components/common/PageTitle.vue'
import {
  PROVIDER_PRESETS,
  PLATFORM_AI_STATUS,
  describePlatformAiError,
  describeTestErrorKind,
  formatCount,
  formatDateTime,
  formatLimit,
  getPlatformAiConfig,
  getPlatformAiUsage,
  maskStudentId,
  testPlatformAi,
  updatePlatformAiConfig,
} from '@/api/platformAi'
import { useAdminAccess } from '@/composables/useAdminAccess'

const { checkAdminAccess } = useAdminAccess()

const TOP_OPTIONS = Object.freeze([5, 10, 20, 50])

function emptyConfig() {
  return {
    available: true,
    configured: false,
    provider: '',
    baseUrl: '',
    modelName: '',
    keyHint: '',
    hasKey: false,
    status: '',
    updatedAt: '',
    updatedByStudentId: '',
  }
}

function emptyUsage() {
  return {
    global: { callCount: 0, tokenCount: 0 },
    today: { date: '', callCount: 0, tokenCount: 0 },
    limits: {
      dailyCallLimit: 0,
      dailyTokenLimit: 0,
      userDailyCallLimit: 0,
      userDailyTokenLimit: 0,
    },
    topUsers: [],
  }
}

/* ---------- 当前状态 ---------- */

const config = ref(emptyConfig())
const loadingConfig = ref(false)
const configError = ref('')

const isActive = computed(() => config.value.status === PLATFORM_AI_STATUS.ACTIVE)
const statusLabel = computed(() => {
  if (config.value.status === PLATFORM_AI_STATUS.ACTIVE) return '已启用'
  if (config.value.status === PLATFORM_AI_STATUS.DISABLED) return '已停用'
  return '未配置'
})
const statusClass = computed(() => {
  if (isActive.value) return 'platform-ai__status--active'
  if (config.value.status === PLATFORM_AI_STATUS.DISABLED) return 'platform-ai__status--disabled'
  return 'platform-ai__status--empty'
})
const keyDisplay = computed(() => {
  if (!config.value.hasKey) return '未配置'
  return config.value.keyHint ? `•••• ${config.value.keyHint}` : '•••• 已保存'
})

async function loadConfig({ quiet = false } = {}) {
  if (loadingConfig.value) return
  loadingConfig.value = true
  configError.value = ''
  try {
    config.value = await getPlatformAiConfig()
    syncForm()
  } catch (error) {
    // quiet：由调用方单独提示（如「已保存但刷新失败」），不污染保存错误文案
    if (quiet) throw error
    configError.value = describePlatformAiError(error)
  } finally {
    loadingConfig.value = false
  }
}

/* ---------- 编辑 ---------- */

const formRef = ref(null)
// 保存 / 停用启用 / 连通性测试共用一把锁：任一动作进行中，另外两个按钮不可点
const busy = ref(false)
const activeAction = ref('')
const saveError = ref('')
const form = reactive({
  provider: '',
  modelName: '',
  baseUrl: '',
  apiKey: '',
})

function syncForm() {
  form.provider = config.value.provider
  form.modelName = config.value.modelName
  form.baseUrl = config.value.baseUrl
  form.apiKey = ''
}

/**
 * base_url 默认只允许 https；若后端当前已返回 http 地址，
 * 说明该主机已进入服务端白名单，允许继续编辑同协议地址。
 */
function isAllowedBaseUrl(value) {
  const raw = String(value || '').trim()
  if (!raw) return true
  if (/^https:\/\//i.test(raw)) return true
  if (/^http:\/\//i.test(raw) && /^http:\/\//i.test(config.value.baseUrl || '')) return true
  return false
}

const rules = {
  provider: [{ required: true, message: '请输入服务商标识', trigger: 'blur' }],
  baseUrl: [
    {
      validator: (_rule, value, callback) => {
        if (!isAllowedBaseUrl(value)) {
          callback(new Error('接口地址需以 https:// 开头（后端白名单内的 http 地址除外）'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

const hasChanges = computed(() => {
  if (form.apiKey.trim()) return true
  return (
    form.provider.trim() !== config.value.provider ||
    form.modelName.trim() !== config.value.modelName ||
    form.baseUrl.trim() !== config.value.baseUrl
  )
})

async function handleSave() {
  if (busy.value) return
  // 进入即加锁：校验是异步的，若等到校验后才置 busy，双击会并发两次 PUT
  busy.value = true
  activeAction.value = 'save'
  saveError.value = ''
  try {
    const valid = await formRef.value?.validate().catch(() => false)
    if (!valid) return

    const patch = {}
    if (form.provider.trim() !== config.value.provider) patch.provider = form.provider.trim()
    if (form.modelName.trim() !== config.value.modelName) patch.modelName = form.modelName.trim()
    if (form.baseUrl.trim() !== config.value.baseUrl) patch.baseUrl = form.baseUrl.trim()
    if (form.apiKey.trim()) patch.apiKey = form.apiKey

    if (!Object.keys(patch).length) {
      ElMessage.info('没有需要保存的修改')
      return
    }

    await updatePlatformAiConfig(patch)
    ElMessage.success('已保存')
    try {
      await loadConfig({ quiet: true })
    } catch {
      ElMessage.warning('配置已保存，但刷新最新状态失败，请稍后手动刷新页面')
    }
  } catch (error) {
    saveError.value = describePlatformAiError(error)
  } finally {
    busy.value = false
    activeAction.value = ''
  }
}

const toggleLabel = computed(() => (isActive.value ? '停用平台算力' : '启用平台算力'))

async function handleToggleStatus() {
  if (busy.value) return
  const nextStatus = isActive.value ? PLATFORM_AI_STATUS.DISABLED : PLATFORM_AI_STATUS.ACTIVE
  const message =
    nextStatus === PLATFORM_AI_STATUS.DISABLED
      ? '停用后平台算力立即不可用：未配置个人密钥的用户会退回「未配置模型」状态，助手不可用，报告与学习规划降级为模板。确认停用？'
      : '启用后，未配置个人密钥的用户将优先使用平台算力，并计入平台每日预算。确认启用？'

  try {
    await ElMessageBox.confirm(
      message,
      nextStatus === 'DISABLED' ? '停用平台算力' : '启用平台算力',
      {
        confirmButtonText: nextStatus === 'DISABLED' ? '确认停用' : '确认启用',
        cancelButtonText: '取消',
        type: 'warning',
      },
    )
  } catch {
    return
  }

  busy.value = true
  activeAction.value = 'toggle'
  saveError.value = ''
  try {
    await updatePlatformAiConfig({ status: nextStatus })
    ElMessage.success(nextStatus === 'DISABLED' ? '平台算力已停用' : '平台算力已启用')
    try {
      await loadConfig({ quiet: true })
    } catch {
      ElMessage.warning('状态已更新，但刷新最新配置失败，请稍后手动刷新页面')
    }
  } catch (error) {
    saveError.value = describePlatformAiError(error)
  } finally {
    busy.value = false
    activeAction.value = ''
  }
}

/* ---------- 连通性测试 ---------- */

const testResult = ref(null)
const testError = ref('')

// 表单一旦改动，旧的测试结果就不再对应当前配置，直接清空
watch(form, () => {
  testResult.value = null
  testError.value = ''
})

const testFailureText = computed(() => {
  const result = testResult.value
  if (!result || result.ok) return ''
  const kindText = describeTestErrorKind(result.errorKind)
  if (kindText) return kindText
  if (result.upstreamStatus != null) {
    return `上游返回 HTTP ${result.upstreamStatus}，请检查服务商状态与模型名`
  }
  return '连通性测试失败，请稍后重试'
})

async function handleTest() {
  if (busy.value) return
  busy.value = true
  activeAction.value = 'test'
  testError.value = ''
  testResult.value = null
  try {
    testResult.value = await testPlatformAi()
  } catch (error) {
    testError.value = describePlatformAiError(error)
  } finally {
    busy.value = false
    activeAction.value = ''
  }
}

/* ---------- 用量 ---------- */

const usage = ref(emptyUsage())
const loadingUsage = ref(false)
const usageError = ref('')
const top = ref(10)

function userLabel(user) {
  const studentId = maskStudentId(user.studentId)
  if (studentId) return studentId
  return user.userId ? `用户 #${user.userId}` : '未知用户'
}

async function loadUsage() {
  if (loadingUsage.value) return
  loadingUsage.value = true
  usageError.value = ''
  try {
    usage.value = await getPlatformAiUsage(top.value)
  } catch (error) {
    usageError.value = describePlatformAiError(error)
  } finally {
    loadingUsage.value = false
  }
}

/* ---------- 初始化 ---------- */

function queryProviders(query, callback) {
  const keyword = String(query || '')
    .trim()
    .toLowerCase()
  const matched = PROVIDER_PRESETS.filter((item) => !keyword || item.includes(keyword))
  callback(matched.map((value) => ({ value })))
}

onMounted(async () => {
  await checkAdminAccess()
  await Promise.all([loadConfig(), loadUsage()])
})
</script>

<style scoped>
.platform-ai {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.platform-ai__panel {
  padding: var(--space-4);
}

.platform-ai__panel-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}

.platform-ai__head-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.platform-ai__heading {
  margin-bottom: var(--space-1);
}

.platform-ai__status {
  padding: 1px 10px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  line-height: 18px;
  font-weight: 500;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.platform-ai__status--active {
  color: var(--color-success);
  background-color: color-mix(in srgb, var(--color-success) 12%, transparent);
}

.platform-ai__status--disabled {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 12%, transparent);
}

.platform-ai__status-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--space-3);
  margin: 0;
}

.platform-ai__status-item--wide {
  grid-column: span 2;
}

.platform-ai__status-item dt {
  font-size: 12px;
  line-height: 17px;
  color: var(--color-label-tertiary);
}

.platform-ai__status-item dd {
  margin: 3px 0 0;
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label);
  overflow-wrap: anywhere;
}

.platform-ai__mono {
  font-family: var(--font-mono, var(--font-display));
  font-size: 13px;
}

.platform-ai__notice {
  margin-bottom: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  font-size: 12px;
  line-height: 18px;
  color: var(--color-warning, var(--color-label-secondary));
  background-color: var(--color-fill-secondary);
}

.platform-ai__form {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--space-3);
  align-items: start;
  max-width: 820px;
}

.platform-ai__field--wide {
  grid-column: 1 / -1;
}

.platform-ai__control {
  width: 100%;
}

.platform-ai__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.platform-ai__hint {
  margin-top: var(--space-2);
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.platform-ai__error {
  margin: var(--space-2) 0;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.platform-ai__test {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
}

.platform-ai__badge {
  padding: 2px 10px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  line-height: 18px;
  font-weight: 500;
}

.platform-ai__badge--ok {
  color: var(--color-success);
  background-color: color-mix(in srgb, var(--color-success) 12%, transparent);
}

.platform-ai__badge--fail {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 12%, transparent);
}

.platform-ai__test-meta {
  font-size: 13px;
  color: var(--color-label-secondary);
}

.platform-ai__test-reason {
  flex-basis: 100%;
  margin: 0;
  font-size: 13px;
  line-height: 19px;
  color: var(--color-danger);
}

.platform-ai__top-select {
  width: 120px;
}

.platform-ai__metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: var(--space-3);
  margin-bottom: var(--space-3);
}

.platform-ai__metric {
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.platform-ai__metric-label {
  font-size: 12px;
  line-height: 17px;
  color: var(--color-label-tertiary);
}

.platform-ai__metric-date {
  margin-left: 6px;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.platform-ai__metric-value {
  margin-top: 4px;
  font-family: var(--font-display);
  font-size: 24px;
  line-height: 30px;
  font-weight: 600;
  color: var(--color-label);
}

.platform-ai__subheading {
  margin: var(--space-4) 0 var(--space-2);
  font-size: 15px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.platform-ai__users {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.platform-ai__user {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
}

.platform-ai__rank {
  width: 20px;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.platform-ai__student {
  min-width: 120px;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.platform-ai__user-metric {
  font-size: 13px;
  color: var(--color-label-secondary);
}

@media (max-width: 767px) {
  .platform-ai__status-item--wide {
    grid-column: auto;
  }

  .platform-ai__metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
