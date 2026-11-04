/**
 * 响应式断点（对应规划文档 §4.4）
 * -------------------------------------------------
 * wide   ≥1440px  三栏：侧边栏停靠 + Inspector 停靠
 * pc     1200–1439 两栏：侧边栏停靠 + Inspector 浮层
 * compact 992–1199 主内容 + 侧边栏抽屉 + Inspector 浮层
 * tablet  768–991  单列：侧边栏抽屉 + Inspector Sheet
 * mobile  <768     单列：侧边栏抽屉 + Inspector Sheet
 *
 * 说明：断点状态用 JS 计算（决定抽屉/停靠的行为差异），具体样式仍由 CSS 负责。
 */
import { computed, onBeforeUnmount, ref } from 'vue'

const WIDE = 1440
const PC = 1200
const COMPACT = 992
const TABLET = 768

export function useBreakpoint() {
  const width = ref(window.innerWidth)

  const updateWidth = () => {
    width.value = window.innerWidth
  }

  window.addEventListener('resize', updateWidth, { passive: true })
  onBeforeUnmount(() => {
    window.removeEventListener('resize', updateWidth)
  })

  /** 当前断点名称，供外壳派生布局状态 */
  const breakpoint = computed(() => {
    if (width.value >= WIDE) return 'wide'
    if (width.value >= PC) return 'pc'
    if (width.value >= COMPACT) return 'compact'
    if (width.value >= TABLET) return 'tablet'
    return 'mobile'
  })

  /** 侧边栏是否停靠（否则走抽屉） */
  const isSidebarDocked = computed(() => breakpoint.value === 'wide' || breakpoint.value === 'pc')

  /** Inspector 是否停靠（仅宽屏三栏） */
  const isInspectorDocked = computed(() => breakpoint.value === 'wide')

  /** Inspector 是否以浮层出现（常规 PC 与紧凑桌面） */
  const isInspectorFloating = computed(
    () => breakpoint.value === 'pc' || breakpoint.value === 'compact',
  )

  return {
    width,
    breakpoint,
    isSidebarDocked,
    isInspectorDocked,
    isInspectorFloating,
  }
}
