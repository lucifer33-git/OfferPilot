<template>
  <div v-if="isDev" class="mock-bar" role="group" aria-label="Mock 场景切换">
    <span class="mock-bar__dot" aria-hidden="true" />
    <span class="mock-bar__label">Mock 场景</span>
    <el-select v-model="scenario" size="small" class="mock-bar__select" @change="applyScenario">
      <el-option
        v-for="item in MOCK_SCENARIOS"
        :key="item.value"
        :label="item.label"
        :value="item.value"
      />
    </el-select>
  </div>
</template>

<script setup>
/**
 * DEV 工具栏：切换 mock 场景（normal / empty / loading / error / restricted）
 * -------------------------------------------------
 * 仅开发模式渲染。切换后写入 sessionStorage 并刷新页面，
 * 让所有已加载的列表/详情按新场景重新请求。
 */
import { ref } from 'vue'
import { MOCK_SCENARIOS, getScenario, setScenario } from '@/mocks/scenario'

const isDev = import.meta.env.DEV
const scenario = ref(getScenario())

function applyScenario(value) {
  if (!isDev) return
  setScenario(value)
  window.location.reload()
}
</script>

<style scoped>
.mock-bar {
  position: fixed;
  right: var(--space-4);
  bottom: var(--space-4);
  z-index: 50;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 6px 10px;
  border-radius: 999px;
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
  box-shadow: var(--shadow-1);
  font-size: 12px;
  color: var(--color-label-secondary);
}

.mock-bar__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--color-accent);
}

.mock-bar__label {
  white-space: nowrap;
}

.mock-bar__select {
  width: 104px;
}

@media (max-width: 767px) {
  .mock-bar {
    right: var(--space-2);
    bottom: calc(var(--space-2) + env(safe-area-inset-bottom, 0px));
  }

  .mock-bar__label {
    display: none;
  }
}
</style>
