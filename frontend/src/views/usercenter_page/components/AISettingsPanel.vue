<template>
  <section class="ai">
    <div v-if="loading" class="surface-card ai__state">
      <el-skeleton :rows="5" animated />
    </div>

    <div v-else-if="loadError" class="surface-card ai__state">
      <el-result icon="warning" title="AI 配置加载失败" :sub-title="loadError">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <template v-else>
      <!-- 当前配置摘要 -->
      <section class="surface-card ai__summary">
        <div class="ai__summary-main">
          <p class="ai__summary-title">
            {{ config ? '已配置' : '尚未配置 AI 服务' }}
            <el-tag v-if="byokStatus" :type="byokStatus.type" size="small" class="ai__status">
              {{ byokStatus.label }}
            </el-tag>
          </p>
          <p v-if="config" class="ai__summary-text">
            {{ config.provider }} · {{ config.model }} · 密钥尾号 {{ config.apiKeyTail }}
          </p>
          <p v-else class="ai__summary-text">
            选择服务商并填写接口信息后，即可在简历生成与报告分析中使用自己的模型。
          </p>
          <p v-if="config" class="ai__summary-meta">最近更新 {{ config.updatedAt }}</p>
        </div>
        <el-button v-if="config" size="small" @click="handleDelete">删除配置</el-button>
      </section>

      <!-- 配置表单：移动端单列 -->
      <section class="surface-card ai__form-card">
        <SectionHeader title="AI 服务配置" description="接口地址可填写官方域名、校内网关或代理地址。" />
        <el-form label-position="top">
          <el-form-item label="服务商">
            <el-select v-model="form.provider" class="ai__control">
              <el-option v-for="provider in PROVIDERS" :key="provider" :label="provider" :value="provider" />
            </el-select>
          </el-form-item>

          <el-form-item label="接口地址 base_url">
            <el-input v-model="form.baseUrl" placeholder="https://api.deepseek.com/v1 或 http://ai-gateway.sufe.edu.cn/v1" />
            <p class="ai__hint">不一定是官方域名，校内网关或代理地址同样可用。</p>
          </el-form-item>

          <el-form-item label="模型名">
            <el-input v-model="form.model" placeholder="如 deepseek-chat / qwen-plus / gpt-4o-mini" />
          </el-form-item>

          <el-form-item label="API Key">
            <el-input
              v-model="form.apiKey"
              type="password"
              show-password
              autocomplete="off"
              :placeholder="keyPlaceholder"
            />
            <p class="ai__hint">已保存的密钥不会完整展示；留空表示沿用已保存的密钥。</p>
          </el-form-item>

          <el-form-item label="使用方式">
            <el-checkbox v-model="sessionOnly">仅本次使用，不保存</el-checkbox>
          </el-form-item>
        </el-form>

        <!-- 测试结果：只展示可读提示，不展示原始报错 -->
        <div v-if="testResult" class="ai__result" :class="testResult.ok ? 'is-ok' : 'is-error'">
          <p v-if="testResult.ok">
            连接成功 · 延迟 {{ testResult.latencyMs }}ms · 可用模型 {{ testResult.models.length }} 个
          </p>
          <p v-else>{{ testResult.message }}</p>
          <ul v-if="testResult.ok" class="ai__models">
            <li v-for="model in testResult.models" :key="model">{{ model }}</li>
          </ul>
        </div>

        <div class="ai__actions">
          <el-button :loading="testing" @click="handleTest">测试连接</el-button>
          <el-button type="primary" :loading="saving" @click="handleSave">保存配置</el-button>
        </div>
      </section>

      <!-- 安全提示 -->
      <section class="surface-card ai__security">
        <SectionHeader title="安全提示" />
        <ul class="ai__security-list">
          <li>API Key 仅用于调用你选择的模型服务商，不用于其他用途。</li>
          <li>配置可随时删除，删除后立即失效。</li>
          <li>密钥不会写入应用日志，也不会出现在前端日志输出中。</li>
        </ul>
      </section>
    </template>
  </section>
</template>

<script setup>
/**
 * 个人中心 · AI 设置
 * -------------------------------------------------
 * 服务商 / base_url / 模型 / API Key 的本地配置；
 * 已配置只展示密钥尾号，不展示完整密钥；
 * 测试连接失败按错误码转成可读提示，不展示原始报错。
 * 数据来自 /api/v1/ai/config mock，接口就绪后可直接切换。
 */
import { computed, ref } from 'vue'

import SectionHeader from '@/components/common/SectionHeader.vue'
import { deleteAiConfig, getAiConfig, saveAiConfig, testAiConnection } from '@/api/resources'
import { useAuthGuard } from '@/composables/useAuthGuard'

const PROVIDERS = ['OpenAI 兼容', 'DeepSeek', '百炼', 'Ollama']

/** 错误码 → 可读提示（不显示服务端原始报错） */
const TEST_ERRORS = {
  5003: '网络不通，请检查接口地址或校内网络后重试。',
  40102: '密钥无效，请检查 API Key 是否正确。',
  40403: '模型不存在，请确认模型名与服务商是否匹配。',
}

const { requireAuth } = useAuthGuard()

const config = ref(null)
const loading = ref(true)
const loadError = ref('')
const sessionOnly = ref(false)
const testing = ref(false)
const saving = ref(false)
const testResult = ref(null)

const form = ref({ provider: 'OpenAI 兼容', baseUrl: '', model: '', apiKey: '' })

const keyPlaceholder = computed(() =>
  config.value ? `已保存，密钥尾号 ${config.value.apiKeyTail}` : '请输入 API Key',
)

/**
 * BYOK 校验状态（供后续接真实契约时复用）：
 * unconfigured 未配置 / verifying 校验中 / verified 校验通过 / failed 校验失败
 * 失败原因只展示 TEST_ERRORS 的可读文案，不透出原始报错。
 */
const byokStatus = computed(() => {
  if (testing.value) return { key: 'verifying', label: '校验中', type: 'info' }
  if (testResult.value?.ok) return { key: 'verified', label: '校验通过', type: 'success' }
  if (testResult.value) return { key: 'failed', label: '校验失败', type: 'danger' }
  if (!config.value) return { key: 'unconfigured', label: '未配置', type: 'info' }
  return null
})

function applyConfig(data) {
  config.value = data
  if (data) {
    form.value = {
      provider: data.provider,
      baseUrl: data.baseUrl,
      model: data.model,
      apiKey: '',
    }
  }
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    applyConfig(await getAiConfig())
  } catch (error) {
    loadError.value = error.message || 'AI 配置加载失败'
  } finally {
    loading.value = false
  }
}

function handleTest() {
  requireAuth(() => performTest())
}

async function performTest() {
  testResult.value = null
  if (!form.value.baseUrl.trim() || !form.value.model.trim()) {
    testResult.value = { ok: false, message: '请先填写接口地址与模型名。' }
    return
  }
  testing.value = true
  try {
    const data = await testAiConnection({ ...form.value })
    testResult.value = { ok: true, ...data }
  } catch (error) {
    testResult.value = {
      ok: false,
      message: TEST_ERRORS[error.code] || '连接失败，请检查配置后重试。',
    }
  } finally {
    testing.value = false
  }
}

function handleSave() {
  requireAuth(() => performSave())
}

async function performSave() {
  if (sessionOnly.value) {
    config.value = {
      provider: form.value.provider,
      baseUrl: form.value.baseUrl,
      model: form.value.model,
      apiKeyTail: form.value.apiKey.slice(-4) || config.value?.apiKeyTail || '----',
      updatedAt: '仅本次会话',
    }
    ElMessage.info('已仅在本次会话生效，未保存到账户')
    return
  }
  saving.value = true
  try {
    applyConfig(await saveAiConfig({ ...form.value }))
    ElMessage.success('配置已保存')
  } catch (error) {
    ElMessage.error(error.message || '保存失败，请稍后重试')
  } finally {
    saving.value = false
  }
}

function handleDelete() {
  requireAuth(() => performDelete())
}

async function performDelete() {
  try {
    await deleteAiConfig()
    config.value = null
    testResult.value = null
    form.value.apiKey = ''
    ElMessage.success('配置已删除')
  } catch (error) {
    ElMessage.error(error.message || '删除失败，请稍后重试')
  }
}

load()
</script>

<style scoped>
.ai {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.ai__state {
  padding: var(--space-4);
}

.ai__summary {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
}

.ai__summary-main {
  flex: 1;
  min-width: 0;
}

.ai__summary-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.ai__status {
  margin-left: 6px;
  vertical-align: middle;
}

.ai__summary-text {
  margin-top: 2px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
  overflow-wrap: anywhere;
}

.ai__summary-meta {
  margin-top: 2px;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.ai__form-card,
.ai__security {
  padding: var(--space-4);
}

.ai__control {
  max-width: 320px;
}

.ai__hint {
  margin-top: 4px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.ai__result {
  margin-bottom: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  font-size: 13px;
  line-height: 20px;
}

.ai__result.is-ok {
  color: var(--color-success, #1f8a4c);
  background-color: var(--color-fill-secondary);
}

.ai__result.is-error {
  color: var(--color-danger, #d70015);
  background-color: var(--color-fill-secondary);
}

.ai__models {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: var(--space-2) 0 0;
  padding: 0;
  list-style: none;
}

.ai__models li {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-surface);
}

.ai__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.ai__security-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: var(--space-2) 0 0;
  padding-left: 1.2em;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

@media (max-width: 767px) {
  .ai__summary {
    align-items: flex-start;
    flex-direction: column;
  }

  .ai__control {
    max-width: none;
  }
}
</style>
