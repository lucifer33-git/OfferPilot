<template>
  <section class="conv" aria-label="助手会话">
    <!-- 空态：命令入口与自由问答都由后端提供，本地不编造答案 -->
    <div v-if="!messages.length && !pending" class="conv__empty">
      <span class="conv__empty-icon">
        <Sparkles :size="22" />
      </span>
      <p class="conv__empty-title">还没有对话</p>
      <p class="conv__empty-desc">
        输入问题即可对话，由你在「模型设置」中配置的模型回答；发送 /help 查看命令。
      </p>
    </div>

    <div v-if="messages.length" class="conv__list">
      <div
        v-for="message in messages"
        :key="message.id"
        class="conv__message"
        :class="[`is-${message.role}`, { 'is-error': message.isError }]"
      >
        <p v-if="message.role === 'user'" class="conv__text">{{ message.text }}</p>

        <template v-else>
          <!-- /help 的结构化命令清单；其余命令直接展示 answer 纯文本 -->
          <ul v-if="message.items?.length" class="conv__items">
            <li v-for="item in message.items" :key="item.title" class="conv__item">
              <span class="conv__item-title">{{ item.title }}</span>
              <span class="conv__item-desc">{{ item.description }}</span>
            </li>
          </ul>
          <p v-else class="conv__answer">{{ message.answer }}</p>

          <p v-if="message.footer" class="conv__footer">{{ message.footer }}</p>

          <!-- 可重试的失败轮次与「前往模型设置」等引导入口 -->
          <div v-if="message.retryable || message.action" class="conv__actions">
            <el-button
              v-if="message.retryable"
              link
              type="primary"
              size="small"
              @click="emit('retry', message)"
            >
              重试
            </el-button>
            <el-button
              v-if="message.action"
              link
              type="primary"
              size="small"
              @click="emit('action', message)"
            >
              {{ message.action.label }}
            </el-button>
          </div>
        </template>
      </div>
    </div>

    <!-- 等待态：后端硬超时 25 秒，这里只做占位提示，不伪造回复 -->
    <div v-if="pending" class="conv__message is-assistant conv__pending" role="status">
      正在思考…
    </div>
  </section>
</template>

<script setup>
/**
 * Inspector · 助手会话区
 * -------------------------------------------------
 * 只负责渲染消息：用户输入、助手 answer（保留换行）、`/help` 的结构化命令清单，
 * 以及失败轮的「重试 / 前往模型设置」入口与等待态。
 * 命令识别、请求与会话管理由 InspectorPanel 负责，本组件不做任何业务判断。
 */
import { Sparkles } from 'lucide-vue-next'

defineProps({
  messages: { type: Array, default: () => [] },
  pending: { type: Boolean, default: false },
})

const emit = defineEmits(['retry', 'action'])
</script>

<style scoped>
.conv {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.conv__empty {
  padding: var(--space-4) var(--space-2);
  text-align: center;
}

.conv__empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  margin-bottom: var(--space-3);
  border-radius: 50%;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.conv__empty-title {
  font-size: 15px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.conv__empty-desc {
  margin-top: var(--space-1);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.conv__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.conv__message {
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  font-size: 13px;
  line-height: 20px;
}

.conv__message.is-user {
  align-self: flex-end;
  max-width: 85%;
  color: #ffffff;
  background-color: var(--color-accent);
  overflow-wrap: anywhere;
}

.conv__message.is-assistant {
  color: var(--color-label);
  background-color: var(--color-fill-secondary);
}

/* 失败轮次：只展示错误文案，不混入助手回复样式 */
.conv__message.is-error {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 8%, var(--color-surface));
}

.conv__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  margin-top: var(--space-1);
}

.conv__pending {
  align-self: flex-start;
  font-style: italic;
  color: var(--color-label-tertiary);
  background-color: var(--color-fill-secondary);
}

.conv__text,
.conv__answer {
  overflow-wrap: anywhere;
}

/* 后端的 answer 是多行纯文本，保留换行 */
.conv__answer {
  white-space: pre-line;
}

.conv__items {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.conv__item {
  display: flex;
  flex-direction: column;
}

.conv__item-title {
  font-weight: 600;
}

.conv__item-desc {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-secondary);
}

.conv__footer {
  margin-top: var(--space-2);
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
  overflow-wrap: anywhere;
}
</style>
