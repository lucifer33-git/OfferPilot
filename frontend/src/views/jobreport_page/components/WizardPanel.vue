<template>
  <section class="wizard">
    <!-- 三步向导：仅呈现步骤结构，不承载流程状态机 -->
    <div class="surface-card">
      <el-steps :active="1" align-center>
        <el-step title="上传资料" description="简历与目标岗位信息" />
        <el-step title="生成报告" description="生成中与失败态待接入" />
        <el-step title="查看报告" description="分节查看并导出 PDF" />
      </el-steps>
    </div>

    <!-- 第一步：上传区占位 -->
    <div class="surface-card wizard__section">
      <SectionHeader
        title="上传资料"
        description="支持的文件格式、大小限制与字段待确认（TODO）。"
      />
      <!-- 上传属于需登录动作：访客可点击，触发后走统一登录拦截 -->
      <div
        class="wizard__dropzone"
        role="button"
        tabindex="0"
        @click="handleUpload"
        @keydown.enter.prevent="handleUpload"
        @keydown.space.prevent="handleUpload"
      >
        <UploadCloud :size="28" class="wizard__dropzone-icon" />
        <p class="wizard__dropzone-title">拖拽文件到此处，或点击选择</p>
        <p class="wizard__dropzone-hint">上传能力待接入（需登录）</p>
      </div>
      <ul class="wizard__notes">
        <li>已上传文件列表（待接入）</li>
        <li>校验失败提示（待接入）</li>
      </ul>
    </div>

    <!-- 底部操作条：向导页吸底 -->
    <div class="wizard__footer">
      <span class="wizard__footer-hint">流程与字段待确认</span>
      <div class="wizard__footer-actions">
        <el-button @click="handleStep('上一步')">上一步</el-button>
        <el-button type="primary" @click="handleStep('下一步')">下一步</el-button>
      </div>
    </div>
  </section>
</template>

<script setup>
/**
 * 求职报告 · 创建向导（§4.6 P-09）
 * -------------------------------------------------
 * 分组表单最大 880px、标签在上、底部操作条吸底。
 * 上传、校验、生成均未接入；按钮可点击，先经登录拦截再提示流程待接入。
 */
import { UploadCloud } from 'lucide-vue-next'

import SectionHeader from '@/components/common/SectionHeader.vue'
import { useAuthGuard } from '@/composables/useAuthGuard'

const { requireAuth } = useAuthGuard()

/** 上传文件：需要登录；已登录时提示上传能力待接入 */
function handleUpload() {
  requireAuth(() => ElMessage.info('文件上传能力待接入'))
}

/** 向导步进：需要登录；已登录时提示流程待接入 */
function handleStep(label) {
  requireAuth(() => ElMessage.info(`${label}流程待接入`))
}
</script>

<style scoped>
.wizard {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.wizard__section {
  padding: var(--space-5);
}

.wizard__dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  padding: var(--space-7) var(--space-4);
  border-radius: var(--radius-card);
  border: 1px dashed var(--color-separator);
  background-color: var(--color-surface-secondary);
  text-align: center;
  cursor: pointer;
  transition: border-color var(--duration-fast) var(--ease-standard);
}

.wizard__dropzone:hover {
  border-color: var(--color-accent);
}

.wizard__dropzone:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

.wizard__dropzone-icon {
  color: var(--color-label-tertiary);
}

.wizard__dropzone-title {
  font-size: 15px;
  color: var(--color-label);
}

.wizard__dropzone-hint {
  font-size: 13px;
  color: var(--color-label-tertiary);
}

.wizard__notes {
  margin-top: var(--space-3);
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.wizard__notes li::before {
  content: '·';
  margin-right: 6px;
}

/* 底部操作条：64px、材质吸底 */
.wizard__footer {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  height: 64px;
  padding: 0 var(--space-4);
  border-radius: var(--radius-card);
  background-color: var(--color-material);
  backdrop-filter: var(--material-blur);
  box-shadow: var(--shadow-1);
}

.wizard__footer-hint {
  font-size: 13px;
  color: var(--color-label-tertiary);
}

.wizard__footer-actions {
  display: flex;
  gap: var(--space-2);
}

@media (max-width: 767px) {
  .wizard__section {
    padding: var(--space-4);
  }

  .wizard__footer-hint {
    display: none;
  }

  .wizard__footer {
    justify-content: flex-end;
  }
}
</style>
