<template>
  <div class="app-shell" :data-breakpoint="breakpoint">
    <!-- 顶部工具栏：固定 60px（移动 56px），材质吸顶 -->
    <AppToolbar
      :sidebar-collapsed="isSidebarDocked ? sidebarCollapsed : true"
      :inspector-open="inspectorOpen"
      @toggle-sidebar="handleToggleSidebar"
      @toggle-inspector="handleToggleInspector"
    />

    <div class="app-shell__body">
      <!-- 侧边栏：宽屏 / 常规 PC 停靠；其余断点改用抽屉 -->
      <AppSidebar
        v-if="isSidebarDocked"
        :collapsed="sidebarCollapsed"
        :class="['app-shell__sidebar', { 'is-collapsed': sidebarCollapsed }]"
      />

      <!-- 主内容：flex:1 + min-width:0，独立滚动，内部用 .page 限制 1120px 居中 -->
      <main class="app-shell__main">
        <RouterView />
      </main>

      <!-- Inspector：仅宽屏停靠；可折叠 -->
      <InspectorPanel
        v-if="isInspectorDocked"
        v-show="inspectorOpen"
        class="app-shell__inspector"
        @close="inspectorOpen = false"
      />
    </div>

    <!-- 常规 PC：Inspector 以浮层出现，点击空白处关闭 -->
    <Transition name="inspector-pop">
      <div v-if="isInspectorFloating && inspectorOpen" class="app-shell__floating">
        <div class="app-shell__floating-mask" @click="inspectorOpen = false" />
        <div class="app-shell__floating-panel">
          <InspectorPanel @close="inspectorOpen = false" />
        </div>
      </div>
    </Transition>

    <!-- 侧边栏抽屉（<1200px）：从左侧滑出 -->
    <el-drawer
      v-model="sidebarDrawerOpen"
      direction="ltr"
      size="280px"
      :with-header="false"
      class="app-shell__drawer"
    >
      <AppSidebar @navigate="sidebarDrawerOpen = false" />
    </el-drawer>

    <!-- Inspector 抽屉 / Sheet（<1200px）：手机端全屏，平板 420px -->
    <el-drawer
      v-model="inspectorDrawerOpen"
      direction="rtl"
      :size="inspectorSheetSize"
      :with-header="false"
      class="app-shell__drawer"
    >
      <InspectorPanel @close="inspectorOpen = false" />
    </el-drawer>

    <!-- 访客触发需登录的操作时，全站共用的登录提示弹层 -->
    <LoginPrompt />

    <!-- DEV ONLY：Mock 场景切换（normal / empty / loading / error / restricted）
         生产构建中该组件为 null，相关代码与 fixtures 不会进入产物 -->
    <component :is="MockScenarioBar" v-if="MockScenarioBar" />
  </div>
</template>

<script setup>
/**
 * AppShell 外壳（规划文档 §4.1 / §4.2 / §4.4）
 * -------------------------------------------------
 * 结构：Toolbar（固定高） + Body（Flex）
 *   Body 内部：Sidebar（停靠可折叠） + 主内容（flex:1 独立滚动） + Inspector（停靠可折叠）
 *
 * 响应式行为：
 * - ≥1440（wide）：三栏停靠；
 * - 1200–1439（pc）：两栏，Inspector 变右侧浮层；
 * - 992–1199（compact）：侧边栏抽屉 + Inspector 浮层；
 * - <992（tablet / mobile）：单列，侧边栏抽屉 + Inspector Sheet。
 *
 * 状态全部收在外壳里，业务页面不感知侧边栏/检查器的形态。
 */
import { computed, defineAsyncComponent, ref } from 'vue'
import { RouterView } from 'vue-router'

import AppToolbar from '@/components/shell/AppToolbar.vue'
import AppSidebar from '@/components/shell/AppSidebar.vue'
import InspectorPanel from '@/components/shell/InspectorPanel.vue'
import LoginPrompt from '@/components/common/LoginPrompt.vue'
import { useBreakpoint } from '@/composables/useBreakpoint'

/** 场景切换条只在开发模式加载；生产构建时该分支会被静态剔除 */
const MockScenarioBar = import.meta.env.DEV
  ? defineAsyncComponent(() => import('@/components/dev/MockScenarioBar.vue'))
  : null

const { breakpoint, isSidebarDocked, isInspectorDocked, isInspectorFloating } = useBreakpoint()

/** 停靠模式下侧边栏是否折叠为图标栏 */
const sidebarCollapsed = ref(false)
/** 抽屉模式下侧边栏是否打开 */
const sidebarDrawerOpen = ref(false)
/** Inspector 是否展开（宽屏默认展开，形成三栏；其余断点默认收起，避免遮挡内容） */
const inspectorOpen = ref(window.innerWidth >= 1440)

/**
 * Inspector 抽屉只在"非停靠、非浮层"时生效。
 * get 为 false 时抽屉不会自动弹出；用户点击 AI 按钮把 inspectorOpen 置 true 才会打开。
 */
const inspectorDrawerOpen = computed({
  get: () => inspectorOpen.value && !isInspectorDocked.value && !isInspectorFloating.value,
  set: (value) => {
    inspectorOpen.value = value
  },
})

/** Sheet 宽度：手机全屏，平板 420px */
const inspectorSheetSize = computed(() => (breakpoint.value === 'mobile' ? '100%' : '420px'))

/** 侧边栏开关：停靠模式折叠/展开，抽屉模式直接打开抽屉 */
function handleToggleSidebar() {
  if (isSidebarDocked.value) {
    sidebarCollapsed.value = !sidebarCollapsed.value
    return
  }
  sidebarDrawerOpen.value = true
}

/** AI 助手开关：统一控制 Inspector 的展开状态 */
function handleToggleInspector() {
  inspectorOpen.value = !inspectorOpen.value
}
</script>

<style scoped>
.app-shell {
  display: flex;
  flex-direction: column;
  /* 桌面应用式外壳：占满视口，主内容独立滚动 */
  height: 100vh;
  height: 100dvh;
  overflow: hidden;
  background-color: var(--color-bg);
}

.app-shell__body {
  display: flex;
  flex: 1;
  min-height: 0;
}

/* 停靠侧边栏：260px，折叠后 76px */
.app-shell__sidebar {
  flex: 0 0 var(--shell-sidebar-width);
  min-width: 0;
  transition: flex-basis var(--duration-base) var(--ease-standard);
}

.app-shell__sidebar.is-collapsed {
  flex-basis: var(--shell-sidebar-width-collapsed);
}

/* 常规 PC 侧边栏收窄到 240px（§4.2） */
[data-breakpoint='pc'] .app-shell__sidebar {
  flex-basis: var(--shell-sidebar-width-compact);
}

/* 主内容：flex:1; min-width:0，独立滚动 */
.app-shell__main {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden;
}

/* 停靠 Inspector：340px，可折叠 */
.app-shell__inspector {
  flex: 0 0 var(--shell-inspector-width);
  min-width: 0;
  border-left: 1px solid var(--color-separator);
}

/* ===== 常规 PC：Inspector 浮层（360px） ===== */
.app-shell__floating {
  position: fixed;
  inset: 0;
  z-index: 40;
  pointer-events: none;
}

.app-shell__floating-mask {
  position: absolute;
  inset: 0;
  background-color: transparent;
  pointer-events: auto;
}

.app-shell__floating-panel {
  position: absolute;
  top: calc(var(--shell-toolbar-height) + var(--space-3));
  right: var(--space-3);
  bottom: var(--space-3);
  width: var(--shell-inspector-width-floating);
  overflow: hidden;
  border-radius: var(--radius-sheet);
  box-shadow: var(--shadow-2);
  pointer-events: auto;
}

/* 浮层出现动效：opacity + translateY(8px)，不超过 350ms */
.inspector-pop-enter-active,
.inspector-pop-leave-active {
  transition: opacity var(--duration-base) var(--ease-standard);
}

.inspector-pop-enter-active .app-shell__floating-panel,
.inspector-pop-leave-active .app-shell__floating-panel {
  transition: transform var(--duration-base) var(--ease-standard);
}

.inspector-pop-enter-from,
.inspector-pop-leave-to {
  opacity: 0;
}

.inspector-pop-enter-from .app-shell__floating-panel,
.inspector-pop-leave-to .app-shell__floating-panel {
  transform: translateY(8px);
}

/* 抽屉内部：侧边栏/检查器自带内边距，去掉 el-drawer 的默认 padding */
.app-shell__drawer :deep(.el-drawer__body) {
  padding: 0;
  overflow: hidden;
}

@media (max-width: 767px) {
  .app-shell__floating-panel {
    right: var(--space-2);
    left: var(--space-2);
    width: auto;
  }
}
</style>
