<template>
  <aside class="demo-entry">
    <p class="demo-entry__title">开发模式 · 演示账号</p>
    <p class="demo-entry__text">演示账号见 README「演示账号」小节，仅用于本地预览。</p>
    <el-button text size="small" @click="fill">填入演示账号</el-button>
  </aside>
</template>

<script setup>
/**
 * 登录页的演示账号入口（DEV ONLY）
 * -------------------------------------------------
 * 仅在开发模式下由 LoginView 动态加载；生产构建不会包含本组件，
 * 演示凭据也只存在于 @/mocks/demoAuth。
 */
import { DEMO_ACCOUNT } from '@/mocks/demoAuth'

const emit = defineEmits(['fill'])

function fill() {
  emit('fill', { account: DEMO_ACCOUNT.phone, password: DEMO_ACCOUNT.password })
}
</script>

<style scoped>
/* 弱化视觉权重，避免被当成正式功能 */
.demo-entry {
  margin-top: var(--space-4);
  padding: var(--space-3);
  border-radius: var(--radius-card);
  background-color: var(--color-fill-secondary);
}

.demo-entry__title {
  font-size: 12px;
  line-height: 16px;
  font-weight: 600;
  color: var(--color-label-secondary);
}

.demo-entry__text {
  margin-top: var(--space-1);
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}
</style>
