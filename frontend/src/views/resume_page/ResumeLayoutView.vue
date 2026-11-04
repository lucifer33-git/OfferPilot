<template>
  <div class="page resume">
    <PageTitle
      title="简历排版"
      description="资料确认 → 目标岗位 → 模板 → 生成与校对 → 预览与导出；LaTeX 编译，MVP 暂未接入。"
    >
      <template #actions>
        <!-- TODO(resume): 生成、导出与 .tex 下载均由服务端任务化编译，这里只保留入口 -->
        <el-button @click="handleGenerate">生成简历</el-button>
        <el-button @click="handleDownloadTex">
          <FileCode2 :size="16" />
          下载 .tex
        </el-button>
        <el-button type="primary" @click="handleExport">
          <FileDown :size="16" />
          导出 PDF
        </el-button>
      </template>
    </PageTitle>

    <!-- 五阶段：页内视图状态，不拆路由 -->
    <div class="surface-card resume__steps">
      <el-steps :active="1" align-center>
        <el-step title="资料确认" />
        <el-step title="目标岗位" />
        <el-step title="选择模板" />
        <el-step title="生成与校对" />
        <el-step title="预览与导出" />
      </el-steps>
    </div>

    <!-- 数据态：loading / error / empty -->
    <div v-if="loading" class="surface-card resume__state">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="error" class="surface-card resume__state">
      <el-result icon="warning" title="简历加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!resume" class="surface-card resume__state">
      <EmptyState
        title="暂无简历数据"
        description="当前为空态场景，可稍后重试查看一份完整的简历样本。"
        :icon="FileText"
      />
    </div>

    <!-- T5 工作区：左侧大纲 + 中间 A4 画布 + 右侧检查器 -->
    <div v-else class="resume__workspace">
      <ResumeOutline class="resume__outline" :resume="resume" />
      <ResumeCanvas class="resume__canvas" :resume="resume" />
      <ResumeInspector class="resume__inspector" :resume="resume" />
    </div>
  </div>
</template>

<script setup>
/**
 * 简历排版（规划文档 §4.6 P-10 / §9.5，模板 T5）
 * -------------------------------------------------
 * 页面只做编排：五阶段步骤条 + 三栏工作区。
 * 简历数据来自 DEV mock；三栏组件接收同一份 resume 对象，
 * 覆盖 loading / error / empty / normal 四态。
 */
import { onMounted } from 'vue'
import { FileCode2, FileDown, FileText } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import PageTitle from '@/components/common/PageTitle.vue'
import { getResume } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'
import { useAuthGuard } from '@/composables/useAuthGuard'
import ResumeOutline from './components/ResumeOutline.vue'
import ResumeCanvas from './components/ResumeCanvas.vue'
import ResumeInspector from './components/ResumeInspector.vue'

const { data: resume, loading, error, load } = useAsyncData(getResume, null)
const { requireAuth } = useAuthGuard()

/** 生成简历 / 导出 PDF / 下载 .tex：需要登录；MVP 只提示生成中，不产出真实文件 */
function handleGenerate() {
  requireAuth(() => ElMessage.info('简历生成能力待接入'))
}

function handleExport() {
  requireAuth(() => ElMessage.info('PDF 生成中：后续由服务端 LaTeX 编译产出'))
}

function handleDownloadTex() {
  requireAuth(() => ElMessage.info('.tex 源文件生成中：完成后与 PDF 一并交付'))
}

onMounted(load)
</script>

<style scoped>
.resume {
  gap: var(--space-4);
}

.resume__steps {
  padding: var(--space-4);
}

.resume__state {
  padding: var(--space-4);
}

.resume__workspace {
  display: flex;
  gap: var(--space-4);
  align-items: stretch;
}

/* 三栏比例：240 / 自适应 / 320（§9.5） */
.resume__outline {
  flex: 0 0 220px;
  min-width: 0;
}

.resume__canvas {
  flex: 1;
  min-width: 0;
}

.resume__inspector {
  flex: 0 0 280px;
  min-width: 0;
}

@media (max-width: 1199px) {
  /* 窄屏先变成单列；后续再按需实现 Outline 抽屉与三段 Tab */
  .resume__workspace {
    flex-direction: column;
  }

  .resume__outline,
  .resume__inspector {
    flex: 1 1 auto;
  }
}
</style>
