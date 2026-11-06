<template>
  <section class="conv" aria-label="助手会话">
    <!-- 空态：保持原有视觉，提示可以先输入 /help -->
    <div v-if="!messages.length" class="conv__empty">
      <span class="conv__empty-icon">
        <Sparkles :size="22" />
      </span>
      <p class="conv__empty-title">还没有对话</p>
      <p class="conv__empty-desc">输入 /help 查看可用命令与产品能力，不需要配置模型密钥。</p>
    </div>

    <div v-else class="conv__list">
      <div
        v-for="message in messages"
        :key="message.id"
        class="conv__message"
        :class="`is-${message.role}`"
      >
        <p v-if="message.text" class="conv__text">{{ message.text }}</p>

        <template v-else>
          <p class="conv__title">{{ message.title }}</p>
          <ul class="conv__items">
            <li v-for="item in message.items" :key="item.title" class="conv__item">
              <span class="conv__item-title">{{ item.title }}</span>
              <span class="conv__item-desc">{{ item.description }}</span>
            </li>
          </ul>
          <p v-if="message.footer" class="conv__footer">{{ message.footer }}</p>
        </template>
      </div>
    </div>
  </section>
</template>

<script setup>
/**
 * Inspector · 助手会话区
 * -------------------------------------------------
 * 只负责渲染消息列表：用户文本、助手文本、助手能力清单。
 * 命令解析由 InspectorPanel 负责，能力清单来自 constants/assistant.js。
 */
import { Sparkles } from 'lucide-vue-next'

defineProps({
  messages: { type: Array, default: () => [] },
})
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

.conv__text {
  overflow-wrap: anywhere;
}

.conv__title {
  margin-bottom: var(--space-1);
  font-weight: 600;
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
