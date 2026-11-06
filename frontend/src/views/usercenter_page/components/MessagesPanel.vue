<template>
  <section
    class="messages surface-card"
    :class="{ 'is-mobile-thread': mobileOpen }"
    aria-label="私信"
  >
    <ConversationList
      class="messages__list"
      :conversations="conversations"
      :active-id="selectedId"
      :loading="listLoading"
      :error="listError"
      @select="selectConversation"
      @retry="loadConversations"
    />

    <MessageThread
      class="messages__thread"
      :conversation="activeConversation"
      :messages="messages"
      :loading="threadLoading"
      :error="threadError"
      :sending="sending"
      :show-back="isMobile"
      @send="handleSend"
      @retry="handleRetry"
      @reload="loadThread"
      @back="mobileOpen = false"
    />
  </section>
</template>

<script setup>
/**
 * 私信面板（MVP 轮询，不使用 WebSocket）
 * -------------------------------------------------
 * - 桌面端左右分栏；移动端整块切换（列表 ↔ 会话）；
 * - 会话列表与消息线程各自维护 loading / error / empty；
 * - 发送采用乐观更新：先插入「发送中」气泡，失败标记可重试；
 * - 每 10s 轮询当前会话与列表（页面隐藏时跳过）。
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import { getConversation, getConversations, markConversationRead, sendMessage } from '@/api/messages'
import { useAuthGuard } from '@/composables/useAuthGuard'
import { useBreakpoint } from '@/composables/useBreakpoint'
import ConversationList from './ConversationList.vue'
import MessageThread from './MessageThread.vue'

const POLL_INTERVAL = 10000

const { breakpoint } = useBreakpoint()
const isMobile = computed(() => breakpoint.value === 'mobile')
const { requireAuth } = useAuthGuard()

const conversations = ref([])
const listLoading = ref(true)
const listError = ref('')

const selectedId = ref('')
const thread = ref(null)
const threadLoading = ref(false)
const threadError = ref('')
const pending = ref([])
const sending = ref(false)
const mobileOpen = ref(false)

const activeConversation = computed(() => {
  if (thread.value && thread.value.id === selectedId.value) return thread.value
  return conversations.value.find((item) => item.id === selectedId.value) || null
})

/** 服务端消息 + 本地乐观消息 */
const messages = computed(() => [...(thread.value?.messages || []), ...pending.value])

async function loadConversations() {
  listLoading.value = true
  listError.value = ''
  try {
    const data = await getConversations()
    conversations.value = data?.list || []
    if (!selectedId.value && conversations.value.length && !isMobile.value) {
      selectConversation(conversations.value[0].id)
    }
  } catch (error) {
    listError.value = error.message || '会话列表加载失败'
  } finally {
    listLoading.value = false
  }
}

async function loadThread(id = selectedId.value) {
  if (!id) return
  threadLoading.value = true
  threadError.value = ''
  try {
    const data = await getConversation(id)
    if (selectedId.value === id) thread.value = data
  } catch (error) {
    threadError.value = error.message || '会话加载失败'
  } finally {
    threadLoading.value = false
  }
}

function selectConversation(id) {
  selectedId.value = id
  mobileOpen.value = true
  pending.value = []
  const item = conversations.value.find((conv) => conv.id === id)
  if (item) item.unread = 0
  loadThread(id)
  // 真实模式同步服务端已读状态；失败静默，不阻塞聊天
  markConversationRead(id)
}

/** 发送需要登录；未登录时走统一拦截提示 */
function handleSend(content) {
  requireAuth(() => performSend(content))
}

async function performSend(content) {
  if (!selectedId.value || sending.value) return
  const conversationId = selectedId.value
  const temp = {
    id: `temp-${Date.now()}`,
    sender: 'me',
    day: '今天',
    time: '刚刚',
    content,
    status: 'sending',
  }
  pending.value.push(temp)
  sending.value = true
  try {
    const saved = await sendMessage(conversationId, content)
    pending.value = pending.value.filter((item) => item.id !== temp.id)
    if (thread.value?.messages) thread.value.messages.push(saved)
    updateSummary(conversationId, content)
  } catch (error) {
    const item = pending.value.find((msg) => msg.id === temp.id)
    if (item) item.status = 'failed'
    ElMessage.error(error.message || '发送失败，请点击重试')
  } finally {
    sending.value = false
  }
}

function handleRetry(message) {
  requireAuth(() => performRetry(message))
}

async function performRetry(message) {
  if (sending.value) return
  const item = pending.value.find((msg) => msg.id === message.id)
  if (!item) return
  item.status = 'sending'
  sending.value = true
  try {
    const saved = await sendMessage(selectedId.value, item.content)
    pending.value = pending.value.filter((msg) => msg.id !== item.id)
    if (thread.value?.messages) thread.value.messages.push(saved)
    updateSummary(selectedId.value, item.content)
  } catch (error) {
    const failed = pending.value.find((msg) => msg.id === message.id)
    if (failed) failed.status = 'failed'
    ElMessage.error(error.message || '重试失败，请稍后再试')
  } finally {
    sending.value = false
  }
}

function updateSummary(id, content) {
  const item = conversations.value.find((conv) => conv.id === id)
  if (item) {
    item.lastMessage = content
    item.updatedAt = '刚刚'
  }
}

/** 轮询：静默刷新当前会话与列表，失败不打断界面 */
async function poll() {
  if (!selectedId.value || document.hidden || sending.value || threadLoading.value) return
  try {
    const [detail, list] = await Promise.all([getConversation(selectedId.value), getConversations()])
    if (detail && detail.id === selectedId.value) thread.value = detail
    if (list?.list) {
      conversations.value = list.list.map((item) => ({
        ...item,
        unread: item.id === selectedId.value ? 0 : item.unread,
      }))
    }
  } catch {
    // 轮询失败静默处理，等待下一次
  }
}

let pollTimer

onMounted(() => {
  loadConversations()
  pollTimer = setInterval(poll, POLL_INTERVAL)
})

onBeforeUnmount(() => {
  clearInterval(pollTimer)
})
</script>

<style scoped>
.messages {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  height: min(660px, calc(100vh - 180px));
  min-height: 480px;
  padding: 0;
  overflow: hidden;
}

.messages__list {
  /* 用背景色差分隔两栏，不再用单边竖线 */
  background-color: var(--color-surface-secondary);
}

.messages__thread {
  min-width: 0;
}

@media (max-width: 767px) {
  .messages {
    display: block;
    height: calc(100vh - 120px);
    min-height: 520px;
  }

  .messages__list {
    height: 100%;
  }

  .messages:not(.is-mobile-thread) .messages__thread {
    display: none;
  }

  .messages.is-mobile-thread .messages__list {
    display: none;
  }

  .messages__thread {
    height: 100%;
  }
}
</style>
