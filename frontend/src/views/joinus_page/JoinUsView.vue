<template>
  <div class="page page--editorial join">
    <PageTitle
      eyebrow="Join Us"
      title="加入我们"
      description="了解平台理念与不同身份的参与方式；以下为编辑式版式骨架，正文待补充。"
    />

    <!-- 编辑式长文：每个区块 64–80px 间距（§4.6 P-12） -->
    <section v-for="section in SECTIONS" :key="section.title" class="join__section">
      <h2 class="text-title-2 join__title">{{ section.title }}</h2>
      <p class="join__body">{{ section.summary }}</p>
      <!-- TODO(content): 具体合作方式、流程与联系方式待补，避免编造承诺 -->
      <p class="join__todo">本节详细内容待补充（TODO）。</p>
    </section>
  </div>
</template>

<script setup>
/**
 * 加入我们（规划文档 §4.6 P-12，模板 T8）
 * -------------------------------------------------
 * 纯静态长文页：大标题 + 分段说明。具体内容（流程、权益、联系方式）
 * 在 README 中没有明确口径，因此仅摆结构并标注 TODO，不编造业务承诺。
 */
import PageTitle from '@/components/common/PageTitle.vue'

const SECTIONS = [
  {
    title: '我们的理念',
    summary: '把求职准备拆解成可执行、可复盘的步骤，让工具服务于人的判断。',
  },
  {
    title: '开发者加入',
    summary: '面向愿意参与平台共建的开发者，说明参与方式与协作边界。',
  },
  {
    title: '高校与企业合作',
    summary: '面向高校与企业的合作方向，便于把平台能力带入真实场景。',
  },
  {
    title: '政府与公益',
    summary: '面向公共服务与公益场景的合作说明。',
  },
]
</script>

<style scoped>
.join {
  gap: var(--space-8);
  padding-top: var(--space-8);
  padding-bottom: var(--space-9);
}

.join__section {
  max-width: 760px;
}

.join__title {
  color: var(--color-label);
}

.join__body {
  margin-top: var(--space-3);
  font-size: 17px;
  line-height: 28px;
  color: var(--color-label-secondary);
}

.join__todo {
  margin-top: var(--space-3);
  font-size: 13px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .join {
    gap: var(--space-6);
    padding-top: var(--space-5);
  }
}
</style>
