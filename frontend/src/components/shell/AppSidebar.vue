<template>
  <nav class="app-sidebar" :class="{ 'is-collapsed': collapsed }" aria-label="主导航">
    <ul class="app-sidebar__groups">
      <li v-for="group in visibleGroups" :key="group.key" class="app-sidebar__group">
        <p v-if="!collapsed" class="app-sidebar__group-title">{{ group.title }}</p>
        <ul>
          <li v-for="item in group.items" :key="item.routeName">
            <el-tooltip
              :content="item.label"
              placement="right"
              :disabled="!collapsed"
              :show-after="300"
            >
              <RouterLink
                :to="{ name: item.routeName }"
                class="app-sidebar__item"
                :class="{ 'is-active': isActive(item.routeName) }"
                :aria-current="isActive(item.routeName) ? 'page' : undefined"
                @click="emit('navigate')"
              >
                <component :is="item.icon" :size="20" class="app-sidebar__icon" />
                <span class="app-sidebar__label">{{ item.label }}</span>
              </RouterLink>
            </el-tooltip>
          </li>
        </ul>
      </li>
    </ul>

    <!-- 底部说明：当前为骨架阶段，提示数据与接口尚未接入 -->
    <p v-if="!collapsed" class="app-sidebar__footnote">
      <!-- TODO: 接口接入后移除此提示 -->
      骨架预览 · 未接入真实数据
    </p>
  </nav>
</template>

<script setup>
/**
 * 侧边栏（规划文档 §4.2 Sidebar）
 * -------------------------------------------------
 * - 停靠模式：由 AppShell 控制宽度（260px / 240px，折叠后 76px），本组件只负责内容与折叠态样式。
 * - 抽屉模式：宽度 100%，不显示折叠态。
 * - 导航数据来自 constants/nav.js，组件不硬编码页面清单。
 */
import { computed, onMounted } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { useAdminAccess } from '@/composables/useAdminAccess'
import { NAV_GROUPS } from '@/constants/nav'

defineProps({
  // 停靠模式下是否折叠为图标栏；抽屉模式恒为 false
  collapsed: { type: Boolean, default: false },
})

const emit = defineEmits(['navigate'])

const route = useRoute()
const router = useRouter()

const { isAdmin, checkAdminAccess } = useAdminAccess()

// 管理员项按 /users/me 的 role 过滤；未确认前不显示，避免普通用户看到入口
const visibleGroups = computed(() =>
  NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => !item.requiresAdmin || isAdmin.value),
  })).filter((group) => group.items.length),
)

onMounted(() => {
  checkAdminAccess()
})

/**
 * 判断导航项是否处于激活态：
 * - 首页只匹配根路径（否则 startsWith('/') 会把所有页面都点亮）；
 * - 其余按"路径本身或子路径"匹配，保证详情页仍高亮所属模块。
 */
function isActive(routeName) {
  if (routeName === 'home') return route.name === 'home'

  const basePath = router.resolve({ name: routeName }).path
  return route.path === basePath || route.path.startsWith(`${basePath}/`)
}
</script>

<style scoped>
.app-sidebar {
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
  height: 100%;
  padding: var(--space-3) var(--space-3) var(--space-4);
  overflow-y: auto;
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
}

.app-sidebar__groups {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.app-sidebar__group-title {
  padding: 0 var(--space-2);
  margin-bottom: var(--space-2);
  font-size: 12px;
  line-height: 16px;
  letter-spacing: 0.01em;
  color: var(--color-label-tertiary);
}

.app-sidebar__item {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 40px;
  padding: 0 var(--space-2);
  margin-bottom: 2px;
  border-radius: 10px;
  color: var(--color-label-secondary);
  transition:
    background-color var(--duration-fast) var(--ease-standard),
    color var(--duration-fast) var(--ease-standard),
    transform var(--duration-fast) var(--ease-standard);
}

.app-sidebar__item:hover {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
}

/* 激活态：只用强调色 + 浅填充，不做左侧粗色条 */
.app-sidebar__item.is-active {
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.app-sidebar__icon {
  flex: 0 0 auto;
}

.app-sidebar__label {
  font-size: 15px;
  line-height: 22px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* 折叠为图标栏：隐藏分组标题与文字，图标居中 */
.is-collapsed .app-sidebar__group-title,
.is-collapsed .app-sidebar__label,
.is-collapsed .app-sidebar__footnote {
  display: none;
}

.is-collapsed .app-sidebar__item {
  justify-content: center;
  padding: 0;
}

.app-sidebar__footnote {
  margin-top: auto;
  padding: 0 var(--space-2);
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}
</style>
