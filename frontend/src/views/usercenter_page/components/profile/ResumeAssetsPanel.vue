<template>
  <section class="assets">
    <SectionHeader
      title="简历资料"
      description="教育经历、项目经历与技能会直接写入画像，生成简历时作为正文来源；新注册用户补完这三块即可不看种子脚本。"
    />

    <EducationEditor />
    <ProjectEditor />
    <SkillsEditor />
  </section>
</template>

<script setup>
/**
 * 个人中心 · 简历资料（画像子资源）
 * -------------------------------------------------
 * 三个录入入口共用真实契约：`/api/v1/users/me/{educations|projects|skills}`。
 * 每个子组件自行加载与保存，互不阻塞；任一模块失败只影响自身区块。
 */
import SectionHeader from '@/components/common/SectionHeader.vue'
import EducationEditor from './EducationEditor.vue'
import ProjectEditor from './ProjectEditor.vue'
import SkillsEditor from './SkillsEditor.vue'
import '@/styles/resume-assets.css'
</script>

<style scoped>
.assets {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  padding: var(--space-4);
}

@media (max-width: 767px) {
  .assets {
    padding: 0;
  }
}
</style>
