<template>
  <canvas ref="canvas" class="starfield" aria-hidden="true" />
</template>

<script setup>
/**
 * 夜间星座背景（纯 Canvas 2D，无第三方依赖）
 * -------------------------------------------------
 * 由 AppShell 放在主内容区，作为绝对定位背景层：
 * - 只画星点与连线，不含行星、飞机、流星等装饰；
 * - `pointer-events: none`，不遮挡内容与交互；
 * - 鼠标排斥与「鼠标—星点」连线保留，事件挂在容器上，坐标按画布 rect 校正。
 *
 * 性能约束（硬要求）：
 * - 粒子数按面积计算但封顶 70，窄屏整体不加载；
 * - devicePixelRatio 封顶 2；
 * - 页面不可见（visibilitychange）时取消 rAF；
 * - 系统「减少动态效果」或移动端窄屏时不启动；
 * - 卸载时清理 rAF、监听、ResizeObserver 与防抖定时器。
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  /** 由父级传入是否启用（仅夜间为 true），不依赖任何主题 store */
  active: { type: Boolean, default: false },
})

const canvas = ref(null)

let ctx = null
let container = null
let rafId = null
let width = 0
let height = 0
let dpr = 1
let particles = []
let resizeTimer = null
let resizeObserver = null

const mouse = { x: -9999, y: -9999, active: false }

const MAX_PARTICLES = 70
const MIN_PARTICLES = 24
const AREA_PER_PARTICLE = 24000
const MAX_DPR = 2
const LINK_DIST = 120
const MOUSE_LINK_DIST = 170
const REPEL_RADIUS = 96
const REPEL_STRENGTH = 1.2

const STAR_COLOR = 'rgba(198, 220, 255, 0.72)'
const LINK_COLOR = 'rgba(110, 160, 230, 0.32)'
const MOUSE_LINK_COLOR = 'rgba(130, 180, 255, 0.38)'

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
// 与现有移动端断点保持一致：<768px 不加载
const narrowScreen = window.matchMedia('(max-width: 767px)')

function shouldRender() {
  return (
    props.active &&
    !reducedMotion.matches &&
    !narrowScreen.matches &&
    document.visibilityState === 'visible'
  )
}

/** 粒子数按容器面积计算，并封顶，避免大屏无限增长 */
function particleCount() {
  const count = Math.floor((width * height) / AREA_PER_PARTICLE)
  return Math.min(MAX_PARTICLES, Math.max(MIN_PARTICLES, count))
}

function buildParticles() {
  particles = Array.from({ length: particleCount() }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    vx: (Math.random() - 0.5) * 0.25,
    vy: (Math.random() - 0.5) * 0.25,
    radius: Math.random() * 1.4 + 0.5,
  }))
}

function resize() {
  if (!canvas.value || !container) return
  width = container.clientWidth
  height = container.clientHeight
  if (!width || !height) return

  dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR)
  canvas.value.width = Math.round(width * dpr)
  canvas.value.height = Math.round(height * dpr)
  canvas.value.style.width = `${width}px`
  canvas.value.style.height = `${height}px`

  ctx = canvas.value.getContext('2d')
  if (!ctx) return
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  buildParticles()
}

function clearCanvas() {
  if (ctx) ctx.clearRect(0, 0, width, height)
}

function drawFrame() {
  if (!ctx) return
  ctx.clearRect(0, 0, width, height)

  for (const p of particles) {
    // 鼠标排斥：只在鼠标进入容器后生效
    if (mouse.active) {
      const dx = p.x - mouse.x
      const dy = p.y - mouse.y
      const dist = Math.hypot(dx, dy)
      if (dist < REPEL_RADIUS && dist > 0) {
        const force = (1 - dist / REPEL_RADIUS) * REPEL_STRENGTH
        p.x += (dx / dist) * force
        p.y += (dy / dist) * force
      }
    }

    p.x += p.vx
    p.y += p.vy

    // 边界回弹
    if (p.x < 0 || p.x > width) p.vx *= -1
    if (p.y < 0 || p.y > height) p.vy *= -1

    ctx.beginPath()
    ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2)
    ctx.fillStyle = STAR_COLOR
    ctx.fill()
  }

  // 星点之间的近邻连线
  for (let i = 0; i < particles.length; i++) {
    for (let j = i + 1; j < particles.length; j++) {
      const dx = particles[i].x - particles[j].x
      const dy = particles[i].y - particles[j].y
      const dist = Math.hypot(dx, dy)
      if (dist >= LINK_DIST) continue
      const opacity = 1 - dist / LINK_DIST
      ctx.beginPath()
      ctx.moveTo(particles[i].x, particles[i].y)
      ctx.lineTo(particles[j].x, particles[j].y)
      ctx.strokeStyle = LINK_COLOR
      ctx.globalAlpha = opacity
      ctx.lineWidth = opacity * 1.1
      ctx.stroke()
    }
  }
  ctx.globalAlpha = 1

  // 鼠标与附近星点的连线
  if (mouse.active) {
    for (const p of particles) {
      const dist = Math.hypot(p.x - mouse.x, p.y - mouse.y)
      if (dist >= MOUSE_LINK_DIST) continue
      const opacity = 1 - dist / MOUSE_LINK_DIST
      ctx.beginPath()
      ctx.moveTo(p.x, p.y)
      ctx.lineTo(mouse.x, mouse.y)
      ctx.strokeStyle = MOUSE_LINK_COLOR
      ctx.globalAlpha = opacity
      ctx.lineWidth = opacity * 0.9
      ctx.stroke()
    }
    ctx.globalAlpha = 1
  }

  rafId = requestAnimationFrame(drawFrame)
}

function start() {
  if (rafId !== null || !ctx || !shouldRender()) return
  if (!width || !height) resize()
  rafId = requestAnimationFrame(drawFrame)
}

function stop() {
  if (rafId !== null) {
    cancelAnimationFrame(rafId)
    rafId = null
  }
  clearCanvas()
}

function sync() {
  if (shouldRender()) {
    start()
  } else {
    stop()
  }
}

/* ---------- 鼠标：监听挂容器，坐标按画布 rect 校正 ---------- */

function handleMouseMove(event) {
  if (!canvas.value) return
  const rect = canvas.value.getBoundingClientRect()
  mouse.x = event.clientX - rect.left
  mouse.y = event.clientY - rect.top
  mouse.active = true
}

function handleMouseLeave() {
  mouse.active = false
  mouse.x = -9999
  mouse.y = -9999
}

/* ---------- 尺寸与可见性 ---------- */

function handleResize() {
  if (resizeTimer) clearTimeout(resizeTimer)
  resizeTimer = setTimeout(() => {
    resize()
    if (rafId === null) sync()
  }, 150)
}

function handleVisibilityChange() {
  sync()
}

function handleMediaChange() {
  sync()
}

onMounted(() => {
  if (!canvas.value) return
  container = canvas.value.parentElement
  if (!container) return

  ctx = canvas.value.getContext('2d')
  if (!ctx) return

  resize()

  container.addEventListener('mousemove', handleMouseMove, { passive: true })
  container.addEventListener('mouseleave', handleMouseLeave)

  if (typeof ResizeObserver === 'function') {
    resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(container)
  }

  document.addEventListener('visibilitychange', handleVisibilityChange)
  reducedMotion.addEventListener('change', handleMediaChange)
  narrowScreen.addEventListener('change', handleMediaChange)

  sync()
})

watch(
  () => props.active,
  () => sync(),
)

onBeforeUnmount(() => {
  stop()
  if (resizeTimer) {
    clearTimeout(resizeTimer)
    resizeTimer = null
  }
  resizeObserver?.disconnect()
  resizeObserver = null
  container?.removeEventListener('mousemove', handleMouseMove)
  container?.removeEventListener('mouseleave', handleMouseLeave)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  reducedMotion.removeEventListener('change', handleMediaChange)
  narrowScreen.removeEventListener('change', handleMediaChange)
  container = null
  ctx = null
  particles = []
})
</script>

<style scoped>
.starfield {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}

/* 双保险：即便父级误传 active，减少动态效果下也不显示 */
@media (prefers-reduced-motion: reduce) {
  .starfield {
    display: none;
  }
}
</style>
