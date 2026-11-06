<template>
  <main class="not-found">
    <p class="not-found__code">404</p>
    <h1 class="text-title-1 not-found__title">页面不存在</h1>
    <p class="not-found__description">链接可能已失效，或路径输入有误。</p>
    <div class="not-found__actions">
      <el-button type="primary" round @click="router.push({ name: 'home' })">返回首页</el-button>
      <el-button text @click="router.back()">返回上一页</el-button>
    </div>
  </main>
</template>

<script setup>
/**
 * 404 兜底（规划文档 §4.6 P-13）
 * -------------------------------------------------
 * 独立全屏页：不套用 AppShell，不做静默重定向，给用户明确的返回路径。
 */
import { useRouter } from 'vue-router'

const router = useRouter()
</script>

<style scoped>
.not-found {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  min-height: 100vh;
  min-height: 100dvh;
  padding: var(--space-6);
  text-align: center;
  background-color: var(--color-bg);
}

.not-found__code {
  font-family: var(--font-display);
  font-size: clamp(56px, 12vw, 96px);
  line-height: 1;
  font-weight: 700;
  letter-spacing: -0.04em;
  color: var(--color-label-quaternary);
}

.not-found__title {
  color: var(--color-label);
}

.not-found__description {
  font-size: 15px;
  color: var(--color-label-secondary);
}

.not-found__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-3);
}
</style>
