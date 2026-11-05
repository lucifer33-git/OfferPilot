<template>
  <aside class="inspector" aria-label="AI 助手检查器">
    <header class="inspector__header">
      <div class="inspector__heading">
        <Sparkles :size="18" class="inspector__heading-icon" />
        <div>
          <p class="inspector__title">AI 助手</p>
          <p class="inspector__subtitle">基于当前页面上下文提供建议</p>
        </div>
      </div>
      <button
        type="button"
        class="inspector__close"
        aria-label="关闭 AI 助手"
        @click="emit('close')"
      >
        <X :size="18" />
      </button>
    </header>

    <div class="inspector__body">
      <!-- 上下文区：只展示页面标题，不读取业务数据 -->
      <section class="inspector__context">
        <p class="inspector__section-label">当前上下文</p>
        <div class="inspector__context-row">
          <el-tag size="small">{{ pageTitle }}</el-tag>
          <!-- TODO(context): 上下文内容（筛选条件、报告、简历草稿）待产品确认 -->
        </div>
      </section>

      <!-- 会话区：暂无接口，先用空状态占位 -->
      <section class="inspector__conversation">
        <div class="inspector__empty">
          <span class="inspector__empty-icon">
            <Sparkles :size="22" />
          </span>
          <p class="inspector__empty-title">还没有对话</p>
          <p class="inspector__empty-desc">AI 助手接入后，可在这里查看会话记录与回复。</p>
        </div>
      </section>
    </div>

    <footer class="inspector__composer">
      <el-input
        v-model="draft"
        type="textarea"
        :rows="3"
        resize="none"
        placeholder="向 AI 助手提问…"
        aria-label="向 AI 助手提问"
      />
      <div class="inspector__composer-actions">
        <!-- TODO(chatbot): 发送接口未接入，点击后先走登录拦截与“待接入”提示 -->
        <span class="inspector__composer-hint">接口待接入</span>
        <el-button type="primary" aria-label="发送" @click="handleSend">
          <SendHorizontal :size="18" />
        </el-button>
      </div>
    </footer>
  </aside>
</template>

<script setup>
/**
 * Inspector 检查器（规划文档 §4.2 Inspector / §4.6 G-01 AI 助手）
 * -------------------------------------------------
 * 位置由外壳决定：≥1440 停靠、1200–1439 浮层、<1200 Sheet 抽屉。
 * 本组件只渲染内容，不关心自己是哪种形态；只有"关闭"事件需要外壳处理。
 * AI 会话能力尚未接入：发送按钮可点击，先经登录拦截再提示“接口待接入”。
 */
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { SendHorizontal, Sparkles, X } from 'lucide-vue-next'

import { useAuthGuard } from '@/composables/useAuthGuard'

const emit = defineEmits(['close'])

const route = useRoute()
const draft = ref('')
const { requireAuth } = useAuthGuard()

/** 当前页标题，作为最基础的上下文提示（meta 已在路由表中维护） */
const pageTitle = computed(() => route.meta.title || '当前页面')

/** 发送消息：需要登录；已登录时提示接口待接入 */
function handleSend() {
  requireAuth(() => ElMessage.info('AI 会话接口待接入'))
}
</script>

<style scoped>
.inspector {
  display: flex;
  flex-direction: column;
  height: 100%;
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
}

.inspector__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-4);
}

.inspector__heading {
  display: flex;
  gap: 10px;
}

.inspector__heading-icon {
  color: var(--color-accent);
  margin-top: 2px;
}

.inspector__title {
  font-size: 17px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.inspector__subtitle {
  margin-top: 2px;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.inspector__close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: var(--radius-sm);
  color: var(--color-label-secondary);
  background-color: transparent;
  cursor: pointer;
}

.inspector__close:hover {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
}

.inspector__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--space-4);
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}

.inspector__section-label {
  margin-bottom: var(--space-2);
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.inspector__context-row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.inspector__conversation {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.inspector__empty {
  text-align: center;
  padding: var(--space-4) var(--space-2);
}

.inspector__empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  margin-bottom: var(--space-3);
  border-radius: 50%;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.inspector__empty-title {
  font-size: 15px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.inspector__empty-desc {
  margin-top: var(--space-1);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.inspector__context {
  padding: var(--space-3);
  border-radius: var(--radius-nested-sheet-lg);
  background-color: var(--color-fill-secondary);
}

.inspector__composer {
  padding: var(--space-3) var(--space-4) var(--space-4);
}

.inspector__composer-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.inspector__composer-hint {
  font-size: 12px;
  color: var(--color-label-tertiary);
}
</style>
