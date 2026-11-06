<template>
  <section class="canvas">
    <!-- 画布工具栏：页码与缩放（缩放能力待接入） -->
    <div class="canvas__toolbar">
      <span class="canvas__page">第 1 / 1 页 · 预览</span>
      <div class="canvas__zoom">
        <el-button size="small" @click="handleZoom('缩小')">−</el-button>
        <span class="canvas__zoom-value">100%</span>
        <el-button size="small" @click="handleZoom('放大')">+</el-button>
      </div>
    </div>

    <!-- A4 纸张：210:297 比例，白色纸张 + 轻阴影 -->
    <div class="canvas__stage">
      <div class="canvas__paper" role="document" aria-label="简历预览">
        <article class="canvas__resume">
          <header class="canvas__header">
            <p class="canvas__name">{{ resume.name }}</p>
            <p class="canvas__headline">{{ resume.targetRole }}</p>
            <p class="canvas__contact">
              {{ resume.school }} · {{ resume.major }} · GPA {{ resume.gpa }}
            </p>
          </header>

          <section class="canvas__section">
            <h4 class="canvas__section-title">教育背景</h4>
            <div v-for="edu in resume.education" :key="edu.school" class="canvas__entry">
              <p class="canvas__entry-head">{{ edu.school }} · {{ edu.major }} · {{ edu.period }}</p>
              <p class="canvas__entry-body">{{ edu.detail }}</p>
            </div>
          </section>

          <section class="canvas__section">
            <h4 class="canvas__section-title">实习经历</h4>
            <div v-for="item in resume.internships" :key="item.company" class="canvas__entry">
              <p class="canvas__entry-head">{{ item.company }} · {{ item.role }} · {{ item.period }}</p>
              <ul class="canvas__bullets">
                <li v-for="bullet in item.bullets" :key="bullet">{{ bullet }}</li>
              </ul>
            </div>
          </section>

          <section class="canvas__section">
            <h4 class="canvas__section-title">项目经历</h4>
            <div v-for="project in resume.projects" :key="project.name" class="canvas__entry">
              <p class="canvas__entry-head">{{ project.name }} · {{ project.role }}</p>
              <ul class="canvas__bullets">
                <li v-for="bullet in project.bullets" :key="bullet">{{ bullet }}</li>
              </ul>
            </div>
          </section>

          <section class="canvas__section">
            <h4 class="canvas__section-title">技能证书</h4>
            <p class="canvas__entry-body">{{ resume.skills.join(' · ') }}</p>
          </section>
        </article>
      </div>
    </div>
  </section>
</template>

<script setup>
/**
 * 简历排版 · A4 画布（§9.5）
 * -------------------------------------------------
 * 只负责纸张比例与预览内容；分页、缩放、导出引擎均未接入。
 * 预览数据来自父页面传入的 mock 简历对象。
 * 画布底色用中性灰，纸张用白色 + 轻阴影，避免"白底看不见纸"。
 */
defineProps({
  resume: { type: Object, required: true },
})

/** 缩放按钮可点击，能力未接入时只给提示，不改变实际比例 */
function handleZoom(label) {
  ElMessage.info(`${label}能力待接入`)
}
</script>

<style scoped>
.canvas {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-width: 0;
}

.canvas__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 32px;
  padding: 0 var(--space-2);
  font-size: 13px;
  color: var(--color-label-secondary);
}

.canvas__zoom {
  display: flex;
  align-items: center;
  gap: var(--space-1);
}

.canvas__zoom-value {
  min-width: 44px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.canvas__stage {
  display: flex;
  justify-content: center;
  padding: var(--space-4);
  border-radius: var(--radius-card);
  background-color: var(--color-surface-secondary);
}

.canvas__paper {
  /* A4 比例：宽高比 210:297 */
  aspect-ratio: 210 / 297;
  width: min(100%, 520px);
  overflow: hidden;
  background-color: #ffffff;
  border-radius: 4px;
  box-shadow: var(--shadow-2);
}

.canvas__resume {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
  padding: 28px 32px;
  font-size: 10px;
  line-height: 15px;
  color: #3a3a3c;
}

.canvas__name {
  font-size: 20px;
  line-height: 26px;
  font-weight: 600;
  color: #1d1d1f;
}

.canvas__headline {
  margin-top: 2px;
  font-size: 11px;
  color: #007aff;
}

.canvas__contact {
  margin-top: 2px;
  font-size: 9px;
  color: #86868b;
}

.canvas__section-title {
  margin: 0 0 4px;
  padding-bottom: 2px;
  border-bottom: 1px solid #e5e5ea;
  font-size: 11px;
  font-weight: 600;
  color: #1d1d1f;
}

.canvas__entry + .canvas__entry {
  margin-top: 6px;
}

.canvas__entry-head {
  font-size: 10px;
  font-weight: 600;
  color: #1d1d1f;
}

.canvas__entry-body {
  margin-top: 1px;
  font-size: 9px;
  color: #3a3a3c;
}

.canvas__bullets {
  margin: 2px 0 0;
  padding-left: 1.2em;
  font-size: 9px;
  line-height: 14px;
  color: #3a3a3c;
}
</style>
