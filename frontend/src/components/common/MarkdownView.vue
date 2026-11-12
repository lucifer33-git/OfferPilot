<template>
  <div
    ref="root"
    class="markdown-view"
    :class="{ 'markdown-view--dense': dense }"
    v-html="html"
  />
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { renderRichText } from '../../utils/markdown'

const props = defineProps({
  source: { type: String, default: '' },
  /** 紧凑模式：知识点卡片等窄容器里使用，压缩段落间距与字号 */
  dense: { type: Boolean, default: false },
})

const root = ref(null)
const rendered = computed(() => renderRichText(props.source))
const html = computed(() => rendered.value.html)

const FALLBACK_DELAY = 0
const IDLE_TIMEOUT = 500

let katexPromise = null
let taskToken = 0
let idleHandle = null
let timeoutHandle = null

/**
 * 公式运行时不进主包：首次出现公式时才拉取 KaTeX 与样式。
 * CSS 由 Vite 单独切块，随动态 import 一并加载。
 */
function loadKatex() {
  if (!katexPromise) {
    katexPromise = Promise.all([
      import('katex'),
      import('katex/dist/katex.min.css'),
    ]).then(([module]) => module.default || module)
  }
  return katexPromise
}

function cancelScheduled() {
  if (idleHandle !== null && typeof window !== 'undefined' && 'cancelIdleCallback' in window) {
    window.cancelIdleCallback(idleHandle)
  }
  idleHandle = null
  if (timeoutHandle !== null) {
    clearTimeout(timeoutHandle)
  }
  timeoutHandle = null
}

async function renderMath(token) {
  const container = root.value
  if (!container) return

  const nodes = container.querySelectorAll('[data-math-index]')
  if (!nodes.length) return

  let katex
  try {
    katex = await loadKatex()
  } catch {
    return
  }
  // 期间内容已被替换或组件已卸载：放弃本次渲染
  if (token !== taskToken || !root.value) return

  const formulas = rendered.value.math
  nodes.forEach((node) => {
    const index = Number(node.getAttribute('data-math-index'))
    const formula = formulas[index]
    if (!formula) return
    try {
      katex.render(formula.tex, node, {
        displayMode: formula.display,
        throwOnError: false,
        strict: 'ignore',
        trust: false,
        output: 'html',
      })
    } catch {
      // 渲染失败时退回源码文本，不阻塞其余内容
      node.textContent = formula.tex
    }
  })
}

/** 把公式渲染推迟到首屏之后：优先 requestIdleCallback，否则下一轮宏任务 */
function scheduleMath() {
  cancelScheduled()
  const token = ++taskToken
  const task = () => {
    idleHandle = null
    timeoutHandle = null
    renderMath(token)
  }
  if (typeof window !== 'undefined' && 'requestIdleCallback' in window) {
    idleHandle = window.requestIdleCallback(task, { timeout: IDLE_TIMEOUT })
    return
  }
  timeoutHandle = setTimeout(task, FALLBACK_DELAY)
}

onMounted(() => {
  if (rendered.value.math.length) {
    scheduleMath()
  }
})

watch(
  () => props.source,
  async () => {
    taskToken += 1
    cancelScheduled()
    await nextTick()
    if (rendered.value.math.length) {
      scheduleMath()
    }
  },
)

onBeforeUnmount(() => {
  taskToken += 1
  cancelScheduled()
})
</script>

<style scoped>
.markdown-view {
  font-size: 14px;
  line-height: 24px;
  color: var(--color-label);
  word-break: break-word;
  overflow-wrap: anywhere;
}

.markdown-view :deep(h1),
.markdown-view :deep(h2),
.markdown-view :deep(h3),
.markdown-view :deep(h4) {
  margin: var(--space-4) 0 var(--space-2);
  font-weight: 600;
  line-height: 1.35;
  color: var(--color-label);
}

.markdown-view :deep(h1) {
  font-size: 22px;
}

.markdown-view :deep(h2) {
  font-size: 18px;
}

.markdown-view :deep(h3),
.markdown-view :deep(h4) {
  font-size: 16px;
}

.markdown-view :deep(p) {
  margin: var(--space-2) 0;
  color: var(--color-label-secondary);
}

.markdown-view :deep(ul),
.markdown-view :deep(ol) {
  margin: var(--space-2) 0;
  padding-left: 22px;
  color: var(--color-label-secondary);
}

.markdown-view :deep(li) {
  margin: 4px 0;
}

.markdown-view :deep(code) {
  padding: 1px 5px;
  border-radius: var(--radius-sm);
  background-color: var(--color-fill-secondary);
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  font-size: 13px;
  color: var(--color-label);
}

.markdown-view :deep(.md-code) {
  margin: var(--space-3) 0;
  padding: var(--space-3);
  overflow-x: auto;
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-md);
  background-color: var(--color-fill-secondary);
}

.markdown-view :deep(.md-code code) {
  padding: 0;
  background: transparent;
  font-size: 13px;
  line-height: 1.6;
}

.markdown-view :deep(blockquote) {
  margin: var(--space-3) 0;
  padding: var(--space-2) var(--space-3);
  border-left: 3px solid var(--color-accent);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  background-color: var(--color-fill-secondary);
  color: var(--color-label-secondary);
}

.markdown-view :deep(table) {
  width: 100%;
  margin: var(--space-3) 0;
  border-collapse: collapse;
  font-size: 13px;
}

.markdown-view :deep(th),
.markdown-view :deep(td) {
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-separator);
  text-align: left;
  color: var(--color-label-secondary);
}

.markdown-view :deep(th) {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
  font-weight: 600;
}

.markdown-view :deep(a) {
  color: var(--color-accent);
  text-decoration: none;
  word-break: break-all;
}

.markdown-view :deep(a:hover) {
  text-decoration: underline;
}

.markdown-view :deep(hr) {
  margin: var(--space-4) 0;
  border: 0;
  border-top: 1px solid var(--color-separator);
}

.markdown-view :deep(strong) {
  color: var(--color-label);
  font-weight: 600;
}

/* 公式：窄屏下长公式横向滚动，不裁剪也不撑破容器 */
.markdown-view :deep(.md-math-inline) {
  display: inline-block;
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  vertical-align: bottom;
}

.markdown-view :deep(.md-math-block),
.markdown-view :deep(.md-math-display) {
  display: block;
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  padding: 2px 0;
}

.markdown-view :deep(.md-math-display .katex),
.markdown-view :deep(.md-math-block .katex),
.markdown-view :deep(.md-math-inline .katex) {
  max-width: none;
}

.markdown-view :deep(.md-math-display .katex-display),
.markdown-view :deep(.md-math-block .katex-display) {
  margin: 0;
}

/* 紧凑模式：知识点卡片等场景，避免 Markdown 的段落外边距撑高布局 */
.markdown-view--dense {
  font-size: 13px;
  line-height: 20px;
}

.markdown-view--dense :deep(h1),
.markdown-view--dense :deep(h2),
.markdown-view--dense :deep(h3),
.markdown-view--dense :deep(h4) {
  margin: 4px 0;
  font-size: 14px;
}

.markdown-view--dense :deep(p) {
  margin: 0;
}

.markdown-view--dense :deep(ul),
.markdown-view--dense :deep(ol) {
  margin: 2px 0;
  padding-left: 18px;
}

.markdown-view--dense :deep(li) {
  margin: 0;
}

.markdown-view--dense :deep(.md-code) {
  margin: var(--space-2) 0;
  padding: var(--space-2);
}
</style>
