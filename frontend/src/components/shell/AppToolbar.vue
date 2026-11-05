<template>
  <header class="app-toolbar">
    <!-- 左侧：侧边栏开关 + 品牌 -->
    <div class="app-toolbar__left">
      <button
        type="button"
        class="toolbar-icon-button"
        :aria-label="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
        @click="emit('toggle-sidebar')"
      >
        <PanelLeftOpen v-if="sidebarCollapsed" :size="20" />
        <PanelLeftClose v-else :size="20" />
      </button>

      <RouterLink to="/" class="app-toolbar__brand" aria-label="OfferPilot 首页">
        <img class="app-toolbar__logo" src="@/assets/imgs/logo.png" alt="" />
        <span class="app-toolbar__brand-name">OfferPilot</span>
      </RouterLink>
    </div>

    <!-- 中间：全局搜索入口（语义未定，先做入口占位） -->
    <div class="app-toolbar__search">
      <!-- TODO(search): 全局搜索能力未确认，当前仅呈现入口，不发起请求 -->
      <el-input model-value="" readonly placeholder="搜索岗位、技能、帖子" aria-label="全局搜索">
        <template #prefix>
          <Search :size="18" class="app-toolbar__search-icon" />
        </template>
      </el-input>
    </div>

    <!-- 右侧：AI 助手、通知、账户 -->
    <div class="app-toolbar__actions">
      <el-tooltip content="AI 助手" placement="bottom">
        <button
          type="button"
          class="toolbar-icon-button"
          :class="{ 'is-active': inspectorOpen }"
          :aria-label="inspectorOpen ? '收起 AI 助手' : '展开 AI 助手'"
          :aria-expanded="inspectorOpen"
          @click="emit('toggle-inspector')"
        >
          <Sparkles :size="20" />
        </button>
      </el-tooltip>

      <el-tooltip content="通知" placement="bottom">
        <button
          type="button"
          class="toolbar-icon-button"
          aria-label="通知（待接入）"
          @click="handleNotify"
        >
          <el-badge is-dot class="app-toolbar__badge">
            <Bell :size="20" />
          </el-badge>
        </button>
      </el-tooltip>

      <el-dropdown trigger="click">
        <button type="button" class="app-toolbar__account" aria-label="账户菜单">
          <!-- 已登录展示头像占位与昵称；访客显示通用图标与“登录” -->
          <span
            class="app-toolbar__avatar"
            :class="{ 'is-demo': currentUser }"
            :aria-hidden="true"
          >
            <template v-if="currentUser">{{ currentUser.avatarText || '演' }}</template>
            <User v-else :size="18" />
          </span>
          <span class="app-toolbar__account-name">
            {{ currentUser ? currentUser.nickname : '登录' }}
          </span>
          <ChevronDown :size="16" />
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <template v-if="currentUser">
              <!-- 个人资料尚未接入，先跳转个人中心 -->
              <el-dropdown-item @click="router.push({ name: 'user-center' })">
                个人中心
              </el-dropdown-item>
            </template>
            <el-dropdown-item v-else @click="handleLogin">登录</el-dropdown-item>
            <el-dropdown-item @click="router.push({ name: 'join-us' })">
              加入我们
            </el-dropdown-item>
            <el-dropdown-item v-if="currentUser" divided @click="handleLogout">
              退出登录
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </header>
</template>

<script setup>
/**
 * 顶部工具栏（规划文档 §4.2 Toolbar）
 * -------------------------------------------------
 * 只负责导航入口与开关，不持有业务状态：
 * - 侧边栏折叠/抽屉由 AppShell 决定，本组件只抛出事件；
 * - Inspector（AI 助手）开关同理；
 * - 搜索能力未确认，当前为只读入口占位（见模板 TODO）。
 */
import { RouterLink, useRoute, useRouter } from 'vue-router'
import {
  Bell,
  ChevronDown,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sparkles,
  User,
} from 'lucide-vue-next'

import { clearToken, currentUser } from '@/composables/useAuth'
import { useAuthGuard } from '@/composables/useAuthGuard'

defineProps({
  // 侧边栏当前是否处于折叠态（仅停靠模式有意义，用于切换图标语义）
  sidebarCollapsed: { type: Boolean, default: false },
  // Inspector 当前是否展开
  inspectorOpen: { type: Boolean, default: false },
})

const emit = defineEmits(['toggle-sidebar', 'toggle-inspector'])

const router = useRouter()
const route = useRoute()
const { requireAuth } = useAuthGuard()

/**
 * 通知中心尚未接入：该动作需要登录，访客点击时由统一拦截提示登录。
 */
function handleNotify() {
  requireAuth(() => ElMessage.info('通知中心待接入'))
}

/** 访客点击「登录」：带上当前地址，登录成功后回跳 */
function handleLogin() {
  router.push({ name: 'login', query: { redirect: route.fullPath || '/' } })
}

/**
 * 退出登录：清除本地占位令牌后停留在当前页面（访客仍可继续浏览）。
 * TODO(auth): 接入真实接口后，应先调用登出接口再清理本地状态。
 */
function handleLogout() {
  clearToken()
  ElMessage.success('已退出登录')
}
</script>

<style scoped>
.app-toolbar {
  position: relative;
  z-index: 30;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  flex: 0 0 var(--shell-toolbar-height);
  height: var(--shell-toolbar-height);
  padding: 0 var(--space-3);
  /* 材质：仅导航层使用半透明 + 模糊；不用单边描边，靠材质与背景差分层 */
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
}

.app-toolbar__left,
.app-toolbar__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.app-toolbar__brand {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding-right: var(--space-2);
  border-radius: var(--radius-sm);
}

.app-toolbar__logo {
  width: 28px;
  height: 28px;
  object-fit: contain;
}

.app-toolbar__brand-name {
  font-family: var(--font-display);
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--color-label);
}

/* 图标按钮统一 40×40，保证点击目标足够大 */
.toolbar-icon-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  padding: 0;
  border: none;
  border-radius: 10px;
  color: var(--color-label-secondary);
  background-color: transparent;
  cursor: pointer;
  transition:
    background-color var(--duration-fast) var(--ease-standard),
    color var(--duration-fast) var(--ease-standard),
    transform var(--duration-fast) var(--ease-standard);
}

.toolbar-icon-button:hover {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
}

.toolbar-icon-button.is-active {
  color: var(--color-accent);
  background-color: var(--color-fill-secondary);
}

.app-toolbar__search {
  flex: 1 1 auto;
  max-width: 420px;
  min-width: 0;
  margin: 0 auto;
}

.app-toolbar__search-icon {
  color: var(--color-label-tertiary);
}

.app-toolbar__badge {
  display: inline-flex;
  align-items: center;
}

.app-toolbar__account {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  height: 40px;
  padding: 0 10px 0 6px;
  border: none;
  border-radius: 10px;
  font-size: 14px;
  color: var(--color-label);
  background-color: transparent;
  cursor: pointer;
}

.app-toolbar__account:hover {
  background-color: var(--color-fill-secondary);
}

.app-toolbar__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-label-secondary);
  background-color: var(--color-fill);
}

.app-toolbar__avatar.is-demo {
  color: #ffffff;
  background-color: var(--color-accent);
}

/* 移动端：工具栏 56px，隐藏搜索与账户文字，保留核心入口 */
@media (max-width: 767px) {
  .app-toolbar {
    flex: 0 0 var(--shell-toolbar-height-mobile);
    height: var(--shell-toolbar-height-mobile);
    padding: 0 var(--space-2);
  }

  .app-toolbar__search,
  .app-toolbar__account-name {
    display: none;
  }
}

@media (max-width: 1199px) {
  .app-toolbar__search {
    max-width: 320px;
  }
}
</style>
