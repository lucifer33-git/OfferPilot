<template>
  <!-- 好友 -->
  <section class="surface-card panel">
    <SectionHeader title="好友" :description="`共 ${center.friends.length} 位好友；搜索能力待接入。`" />
    <div class="panel__search">
      <el-input v-model="friendId" placeholder="输入好友唯一 ID" />
      <el-button @click="emit('search-friend')">搜索</el-button>
    </div>
    <ul class="panel__friends">
      <li v-for="friend in center.friends" :key="friend.id" class="panel__friend">
        <span class="panel__friend-avatar">{{ friend.avatarText }}</span>
        <div class="panel__friend-info">
          <p class="panel__friend-name">{{ friend.name }}</p>
          <p class="panel__friend-meta">{{ friend.school }}</p>
          <p class="panel__friend-role">{{ friend.targetRole }}</p>
        </div>
      </li>
    </ul>
  </section>
</template>

<script setup>
/**
 * 个人中心 · 好友面板
 * -------------------------------------------------
 * 好友数据来自 mock；搜索能力待接入。
 */
import { ref } from 'vue'

import SectionHeader from '@/components/common/SectionHeader.vue'

defineProps({
  center: { type: Object, required: true },
})

const emit = defineEmits(['search-friend'])

const friendId = ref('')
</script>

<style scoped>
.panel {
  padding: var(--space-4);
}

.panel__search {
  display: flex;
  gap: var(--space-2);
  max-width: 420px;
  margin-bottom: var(--space-3);
}

.panel__friends {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.panel__friend {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2);
  border-radius: var(--radius-card);
  background-color: var(--color-fill-secondary);
}

.panel__friend-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 50%;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
  background-color: var(--color-surface);
}

.panel__friend-info {
  min-width: 0;
}

.panel__friend-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label);
}

.panel__friend-meta,
.panel__friend-role {
  font-size: 11px;
  color: var(--color-label-tertiary);
}
</style>
