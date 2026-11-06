<template>
  <aside class="inspector" aria-label="AI 助手检查器">
    <header class="inspector__header">
      <div class="inspector__heading">
        <Sparkles :size="18" class="inspector__heading-icon" />
        <div>
          <p class="inspector__title">AI 助手</p>
          <p class="inspector__subtitle">支持 /help 命令；自由问答接口待接入</p>
        </div>
      </div>
      <button
        type="button"
        class="inspector__close"
        aria-label="关闭 AI 助手"
        @click="emit('close')"
      >
        <X :size="18" />
      </button>
    </header>

    <div class="inspector__body">
      <!-- 上下文区：只展示页面标题，不读取业务数据 -->
      <section class="inspector__context">
        <p class="inspector__section-label">当前上下文</p>
        <div class="inspector__context-row">
          <el-tag size="small">{{ pageTitle }}</el-tag>
          <!-- TODO(context): 上下文内容（筛选条件、报告、简历草稿）待产品确认 -->
        </div>
      </section>

      <!-- 会话区：本地命令（/help）可用；自由问答接口待接入 -->
      <InspectorConversation :messages="messages" class="inspector__conversation" />
    </div>

    <footer class="inspector__composer">
      <el-input
        v-model="draft"
        type="textarea"
        :rows="3"
        resize="none"
        placeholder="输入消息，或 /help 查看命令"
        aria-label="向 AI 助手提问"
      />
      <div class="inspector__composer-actions">
        <span class="inspector__composer-hint">/help 免密钥可用</span>
        <el-button
          type="primary"
          aria-label="发送"
          :loading="sending"
          :disabled="sending"
          @click="handleSend"
        >
          <SendHorizontal :size="18" />
        </el-button>
      </div>
    </footer>
  </aside>
</template>

<script setup>
/**
 * Inspector 检查器（规划文档 §4.2 Inspector / §4.6 G-01 AI 助手）
 * -------------------------------------------------
 * 位置由外壳决定：≥1440 停靠、1200–1439 浮层、<1200 Sheet 抽屉。
 * 本组件只渲染内容，不关心自己是哪种形态；只有"关闭"事件需要外壳处理。
 * 命令入口：输入以 `/` 开头时提交后端 `POST /agent/commands`，
 * 由后端解析 `/help`、`/gaps`、`/metric`、`/resources` 并返回知识库内容；
 * `/gaps` 需要登录，先走现有的 requireAuth 流程，未登录不发起请求。
 * 自由问答接口仍未发布，非命令输入只提示待接入，不编造回答。
 */
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { SendHorizontal, Sparkles, X } from 'lucide-vue-next'

import { describeAgentError, runAgentCommand } from '@/api/agent'
import { useAuthGuard } from '@/composables/useAuthGuard'
import InspectorConversation from './InspectorConversation.vue'

const emit = defineEmits(['close'])

const route = useRoute()
const draft = ref('')
const messages = ref([])
const sending = ref(false)
let messageSeq = 0
const { requireAuth } = useAuthGuard()

/** 当前页标题，作为最基础的上下文提示（meta 已在路由表中维护） */
const pageTitle = computed(() => route.meta.title || '当前页面')

function appendMessage(message) {
  messageSeq += 1
  messages.value.push({ id: `msg-${messageSeq}`, ...message })
}

/** 取命令名（不含参数），仅用于判断是否需要先登录 */
function commandName(text) {
  return text.slice(1).split(/\s+/)[0]?.toLowerCase() || ''
}

async function sendCommand(text) {
  draft.value = ''
  appendMessage({ role: 'user', text })
  sending.value = true
  try {
    const result = await runAgentCommand(text)
    // 纯 /help 用结构化 skills 渲染；带关键词时 answer 已含检索结果，直接用纯文本
    const useSkills = result.skills.length > 0 && result.entries.length === 0
    appendMessage({
      role: 'assistant',
      answer: useSkills ? '' : result.answer,
      items: useSkills
        ? result.skills.map((item) => ({
            title: item.usage,
            description: `${item.description}${item.requires_auth ? '（需登录）' : ''}`,
          }))
        : [],
      footer: result.suggestions.length ? `推荐命令：${result.suggestions.join('、')}` : '',
    })
  } catch (err) {
    appendMessage({ role: 'assistant', answer: describeAgentError(err) })
  } finally {
    sending.value = false
  }
}

/** 命令入口：/gaps 需要登录；其余命令连同未知命令都交给后端判定（10010） */
async function handleSend() {
  const text = draft.value.trim()
  if (!text || sending.value) return

  if (!text.startsWith('/')) {
    // 自由问答需要登录；后端 AI 会话接口未发布前不编造回复
    requireAuth(() => {
      draft.value = ''
      appendMessage({ role: 'user', text })
      appendMessage({
        role: 'assistant',
        answer: '自由问答需要后端 AI 助手接口，当前版本尚未发布；可先使用 /help 查看现有能力。',
      })
    })
    return
  }

  if (commandName(text) === 'gaps' && !requireAuth()) return
  await sendCommand(text)
}
</script>

<style scoped>
.inspector {
  display: flex;
  flex-direction: column;
  height: 100%;
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
}

.inspector__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-4);
}

.inspector__heading {
  display: flex;
  gap: 10px;
}

.inspector__heading-icon {
  color: var(--color-accent);
  margin-top: 2px;
}

.inspector__title {
  font-size: 17px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.inspector__subtitle {
  margin-top: 2px;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.inspector__close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: var(--radius-sm);
  color: var(--color-label-secondary);
  background-color: transparent;
  cursor: pointer;
}

.inspector__close:hover {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
}

.inspector__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--space-4);
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}

.inspector__section-label {
  margin-bottom: var(--space-2);
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.inspector__context-row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.inspector__conversation {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.inspector__context {
  padding: var(--space-3);
  border-radius: var(--radius-nested-sheet-lg);
  background-color: var(--color-fill-secondary);
}

.inspector__composer {
  padding: var(--space-3) var(--space-4) var(--space-4);
}

.inspector__composer-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.inspector__composer-hint {
  font-size: 12px;
  color: var(--color-label-tertiary);
}
</style>
