<template>
  <section class="conv-list" aria-label="会话列表">
    <header class="conv-list__header">
      <p class="conv-list__title">会话</p>
      <span v-if="conversations.length" class="conv-list__count">{{ conversations.length }} 个</span>
    </header>

    <div v-if="loading" class="conv-list__state">
      <el-skeleton :rows="5" animated />
    </div>

    <div v-else-if="error" class="conv-list__state">
      <p class="conv-list__error">{{ error }}</p>
      <el-button size="small" @click="emit('retry')">重试</el-button>
    </div>

    <EmptyState
      v-else-if="!conversations.length"
      class="conv-list__empty"
      title="暂无会话"
      description="收到新消息后会出现在这里。"
      :icon="MessagesSquare"
    />

    <ul v-else class="conv-list__items">
      <li v-for="conv in conversations" :key="conv.id">
        <button
          type="button"
          class="conv-list__item"
          :class="{ 'is-active': conv.id === activeId }"
          @click="emit('select', conv.id)"
        >
          <span class="conv-list__avatar">
            {{ conv.avatarText }}
            <span v-if="conv.unread" class="conv-list__badge">{{ conv.unread }}</span>
          </span>
          <span class="conv-list__main">
            <span class="conv-list__head">
              <span class="conv-list__name">{{ conv.name }}</span>
              <span class="conv-list__time">{{ conv.updatedAt }}</span>
            </span>
            <span class="conv-list__preview">{{ conv.lastMessage }}</span>
          </span>
        </button>
      </li>
    </ul>
  </section>
</template>

<script setup>
/**
 * 私信 · 会话列表
 * -------------------------------------------------
 * 头像、最后一条消息、未读数与时间；覆盖 loading / error / empty。
 */
import { MessagesSquare } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'

defineProps({
  conversations: { type: Array, default: () => [] },
  activeId: { type: String, default: '' },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['select', 'retry'])
</script>

<style scoped>
.conv-list {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background-color: var(--color-surface);
}

.conv-list__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-3) var(--space-3) var(--space-2);
  border-bottom: 1px solid var(--color-separator);
}

.conv-list__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.conv-list__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.conv-list__state {
  padding: var(--space-3);
}

.conv-list__error {
  margin-bottom: var(--space-2);
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.conv-list__empty {
  padding: var(--space-6) var(--space-3);
}

.conv-list__items {
  flex: 1;
  min-height: 0;
  margin: 0;
  padding: var(--space-1);
  overflow-y: auto;
  list-style: none;
}

.conv-list__item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  width: 100%;
  padding: var(--space-2);
  border: none;
  border-radius: var(--radius-sm);
  font: inherit;
  text-align: left;
  background-color: transparent;
  cursor: pointer;
}

.conv-list__item:hover {
  background-color: var(--color-fill-secondary);
}

.conv-list__item.is-active {
  background-color: var(--color-fill);
}

.conv-list__avatar {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border-radius: 50%;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
  background-color: var(--color-fill-secondary);
}

.conv-list__badge {
  position: absolute;
  top: -4px;
  right: -4px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 8px;
  font-size: 10px;
  line-height: 16px;
  text-align: center;
  color: #ffffff;
  background-color: var(--color-accent);
}

.conv-list__main {
  flex: 1;
  min-width: 0;
}

.conv-list__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
}

.conv-list__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.conv-list__time {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

.conv-list__preview {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-top: 2px;
  font-size: 12px;
  color: var(--color-label-tertiary);
}
</style>
