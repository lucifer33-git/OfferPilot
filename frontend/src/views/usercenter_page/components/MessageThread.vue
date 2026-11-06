<template>
  <section class="thread" aria-label="聊天面板">
    <header class="thread__header">
      <button v-if="showBack" type="button" class="thread__back" aria-label="返回会话列表" @click="emit('back')">
        <ChevronLeft :size="18" />
      </button>

      <div v-if="conversation" class="thread__peer">
        <span class="thread__avatar">{{ conversation.avatarText }}</span>
        <div class="thread__identity">
          <p class="thread__name">{{ conversation.name }}</p>
          <p
            v-if="conversation.school || conversation.targetRole"
            class="thread__meta"
          >{{ [conversation.school, conversation.targetRole].filter(Boolean).join(' · ') }}</p>
        </div>
      </div>
      <p v-else class="thread__meta">选择一个会话</p>
    </header>

    <div class="thread__body">
      <div v-if="loading" class="thread__state">
        <el-skeleton :rows="5" animated />
      </div>

      <div v-else-if="error" class="thread__state">
        <p class="thread__error">{{ error }}</p>
        <el-button size="small" @click="emit('reload')">重试</el-button>
      </div>

      <EmptyState
        v-else-if="!conversation"
        title="选择一个会话开始聊天"
        description="左侧列表展示最后一条消息与未读数。"
        :icon="MessagesSquare"
      />

      <EmptyState
        v-else-if="!messages.length"
        title="还没有消息"
        description="发一句话，开始这次对话。"
        :icon="MessageCircle"
      />

      <div v-else class="thread__scroll">
        <div v-for="group in groups" :key="group.day" class="thread__group">
          <p class="thread__day">{{ group.day }}</p>
          <div
            v-for="msg in group.items"
            :key="msg.id"
            class="thread__row"
            :class="{ 'is-me': msg.sender === 'me' }"
          >
            <span v-if="msg.sender !== 'me'" class="thread__bubble-avatar">
              {{ conversation.avatarText }}
            </span>
            <div class="thread__bubble-wrap">
              <p class="thread__bubble">{{ msg.content }}</p>
              <div class="thread__detail">
                <span>{{ msg.time }}</span>
                <span v-if="msg.status === 'sending'" class="thread__status">发送中…</span>
                <button
                  v-else-if="msg.status === 'failed'"
                  type="button"
                  class="thread__retry"
                  @click="emit('retry', msg)"
                >
                  发送失败，点击重试
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="conversation" class="thread__composer">
      <textarea
        v-model="draft"
        class="thread__input"
        rows="2"
        placeholder="输入消息，Enter 发送，Shift+Enter 换行"
        @keydown="handleKeydown"
      />
      <el-button type="primary" :loading="sending" @click="send">
        {{ sending ? '发送中' : '发送' }}
      </el-button>
    </div>
  </section>
</template>

<script setup>
/**
 * 私信 · 聊天面板
 * -------------------------------------------------
 * 左右分列消息气泡、按日期分组；Enter 发送 / Shift+Enter 换行；
 * 支持 loading / error / empty，以及在气泡下方标记发送中、发送失败可重试。
 */
import { computed, ref } from 'vue'
import { ChevronLeft, MessageCircle, MessagesSquare } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'

const props = defineProps({
  conversation: { type: Object, default: null },
  messages: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  sending: { type: Boolean, default: false },
  showBack: { type: Boolean, default: false },
})

const emit = defineEmits(['send', 'retry', 'back', 'reload'])

const draft = ref('')

/** 按日期分组：同一天的消息放在同一组，渲染日期分隔线 */
const groups = computed(() => {
  const result = []
  props.messages.forEach((message) => {
    const last = result[result.length - 1]
    if (!last || last.day !== message.day) {
      result.push({ day: message.day, items: [message] })
    } else {
      last.items.push(message)
    }
  })
  return result
})

/** Enter 发送，Shift+Enter 换行；输入法组装中不拦截 */
function handleKeydown(event) {
  if (event.key !== 'Enter') return
  if (event.shiftKey || event.isComposing) return
  event.preventDefault()
  send()
}

function send() {
  const content = draft.value.trim()
  if (!content || props.sending) return
  emit('send', content)
  draft.value = ''
}
</script>

<style scoped>
.thread {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background-color: var(--color-surface);
}

.thread__header {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3) var(--space-3);
}

.thread__back {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: none;
  border-radius: 50%;
  color: var(--color-label-secondary);
  background-color: transparent;
  cursor: pointer;
}

.thread__back:hover {
  background-color: var(--color-fill-secondary);
}

.thread__peer {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-width: 0;
}

.thread__avatar,
.thread__bubble-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border-radius: 50%;
  color: var(--color-label);
  background-color: var(--color-fill-secondary);
}

.thread__avatar {
  width: 34px;
  height: 34px;
  font-size: 13px;
  font-weight: 600;
}

.thread__bubble-avatar {
  width: 26px;
  height: 26px;
  font-size: 11px;
}

.thread__identity { min-width: 0; }

.thread__name {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.thread__meta {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.thread__body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.thread__state {
  padding: var(--space-3);
  font-size: 13px;
  color: var(--color-label-secondary);
}

.thread__error {
  margin-bottom: var(--space-2);
}

.thread__scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--space-3);
}

.thread__group + .thread__group { margin-top: var(--space-3); }

.thread__day {
  margin-bottom: var(--space-2);
  text-align: center;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.thread__row {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-bottom: 10px;
}

.thread__row.is-me { justify-content: flex-end; }

.thread__bubble-wrap { max-width: 76%; min-width: 0; }

.thread__bubble {
  padding: 8px 12px;
  border-radius: 14px;
  border-bottom-left-radius: 4px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label);
  background-color: var(--color-fill-secondary);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.thread__row.is-me .thread__bubble {
  border-radius: 14px;
  border-bottom-right-radius: 4px;
  color: #ffffff;
  background-color: var(--color-accent);
}

.thread__detail {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 2px;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.thread__row.is-me .thread__detail {
  justify-content: flex-end;
}

.thread__retry {
  padding: 0;
  border: none;
  font: inherit;
  color: var(--color-danger, #d70015);
  background: transparent;
  cursor: pointer;
}

.thread__composer {
  display: flex;
  align-items: flex-end;
  gap: var(--space-2);
  padding: var(--space-3);
}

.thread__input {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  padding: 10px 12px;
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-sm);
  font: inherit;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label);
  background-color: var(--color-surface);
  resize: vertical;
  outline: none;
}

.thread__input:focus {
  border-color: var(--color-accent);
}

@media (max-width: 767px) {
  .thread__bubble-wrap {
    max-width: 82%;
  }
}
</style>
