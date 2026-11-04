<template>
  <!-- 资料 -->
  <section v-if="tab === '资料'" class="surface-card panel">
    <SectionHeader title="个人资料" description="字段来自本地样本；保存能力待接入。" />
    <el-form label-position="top">
      <div class="panel__form-row">
        <el-form-item label="昵称">
          <el-input v-model="form.nickname" placeholder="待填写" />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" placeholder="待填写" />
        </el-form-item>
      </div>
      <el-form-item label="目标岗位">
        <el-input v-model="form.targetRole" placeholder="待填写" />
      </el-form-item>
    </el-form>
    <div class="panel__actions">
      <span class="panel__hint">保存能力待接入；当前不扣积分</span>
      <el-button type="primary" @click="emit('save')">保存</el-button>
    </div>
  </section>

  <!-- 通知 -->
  <section v-else class="surface-card panel">
    <SectionHeader title="通知" :description="`共 ${center.notifications.length} 条，含未读标记。`" />
    <ul class="panel__notices">
      <li
        v-for="notice in center.notifications"
        :key="notice.id"
        class="panel__notice"
        :class="{ 'is-unread': !notice.read }"
      >
        <span class="panel__notice-dot" aria-hidden="true" />
        <div class="panel__notice-main">
          <p class="panel__notice-title">
            {{ notice.title }}
            <span class="panel__notice-type">{{ notice.type }}</span>
          </p>
          <p class="panel__notice-content">{{ notice.content }}</p>
        </div>
        <span class="panel__notice-time">{{ notice.time }}</span>
      </li>
    </ul>
  </section>
</template>

<script setup>
/**
 * 个人中心 · 资料 / 通知面板
 * -------------------------------------------------
 * 表单仅本地状态，数据加载后由 mock 资料填充，不提交、不持久化。
 */
import { reactive, watch } from 'vue'

import SectionHeader from '@/components/common/SectionHeader.vue'

const props = defineProps({
  center: { type: Object, required: true },
  tab: { type: String, required: true },
})

const emit = defineEmits(['save'])

const form = reactive({ nickname: '', email: '', targetRole: '' })

watch(
  () => props.center?.profile,
  (profile) => {
    if (!profile) return
    form.nickname = profile.name
    form.email = profile.email
    form.targetRole = profile.targetRole
  },
  { immediate: true },
)
</script>

<style scoped>
.panel {
  padding: var(--space-4);
}

.panel__form-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
}

.panel__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
}

.panel__hint {
  margin-right: auto;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.panel__notices {
  display: flex;
  flex-direction: column;
  margin: var(--space-2) 0 0;
  padding: 0;
  list-style: none;
}

.panel__notice {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
  padding: var(--space-3) 0;
}

.panel__notice + .panel__notice {
  border-top: 1px solid var(--color-separator);
}

.panel__notice-dot {
  width: 6px;
  height: 6px;
  margin-top: 6px;
  flex-shrink: 0;
  border-radius: 50%;
  background-color: transparent;
}

.panel__notice.is-unread .panel__notice-dot {
  background-color: var(--color-accent);
}

.panel__notice-main {
  min-width: 0;
}

.panel__notice-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.panel__notice.is-unread .panel__notice-title {
  color: var(--color-accent);
}

.panel__notice-type {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 400;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.panel__notice-content {
  margin-top: 2px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.panel__notice-time {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .panel__form-row {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 767px) {
  .panel__notice-time {
    display: none;
  }
}
</style>
