<template>
  <div class="page home">
    <!-- Hero：Display 大字 + 简短说明 + 主 CTA -->
    <section class="home__hero">
      <p class="home__eyebrow">OfferPilot · 学习与求职辅助</p>
      <h1 class="text-display home__title">看懂能力缺口，再安排学习与准备。</h1>
      <p class="home__lead">
        我们把公开岗位数据聚合成技能需求与目标人群分布，帮助你判断该学什么、补什么；平台不展示具体岗位，也不提供投递。
      </p>
      <div class="home__actions">
        <el-button type="primary" round @click="router.push({ name: 'dashboard' })">
          进入数据仪表盘
        </el-button>
        <el-button text @click="router.push({ name: 'study-plan' })">查看学习规划</el-button>
      </div>
      <!-- 诚实标注数据口径：样本仅覆盖两家公司，来源条给出具体范围 -->
      <p class="home__note">数据来自公开岗位样本，仅做聚合统计；样本范围与统计口径见下方来源说明。</p>
    </section>

    <!-- 数据概览与技能缺口：loading / error / empty / normal 四态 -->
    <HomeHighlights />

    <!-- 功能区：4 个入口卡片（Grid） -->
    <section class="home__section">
      <SectionHeader
        title="核心功能"
        description="围绕能力诊断、学习规划与求职准备的四项能力。"
      />
      <div class="card-grid">
        <RouterLink
          v-for="feature in FEATURES"
          :key="feature.routeName"
          :to="{ name: feature.routeName }"
          class="home__feature"
        >
          <span class="home__feature-icon">
            <component :is="feature.icon" :size="22" />
          </span>
          <span class="home__feature-title">{{ feature.title }}</span>
          <span class="home__feature-description">{{ feature.description }}</span>
          <span class="home__feature-more">
            进入
            <ArrowUpRight :size="16" />
          </span>
        </RouterLink>
      </div>
    </section>

    <!-- 平台说明：编辑式排版，具体文案待产品确认 -->
    <section class="home__section home__editorial">
      <SectionHeader title="平台说明" description="文案与口径待产品确认，先保留阅读版式。" />
      <div class="surface-card home__editorial-body">
        <p>
          OfferPilot
          面向求职准备过程，把分散在能力诊断、学习计划、报告生成与简历排版中的动作组织成连续流程。
        </p>
        <!-- TODO(content): 平台介绍、适用场景与使用说明待补充，避免编造业务承诺 -->
        <p class="home__todo">平台介绍正文与截图素材待补充（TODO）。</p>
      </div>
    </section>

    <!-- 页面索引：低调的胶囊导航，替代浮夸的锚点卡片 -->
    <section class="home__section">
      <SectionHeader title="页面索引" description="全部页面入口，便于快速跳转。" />
      <ul class="home__index">
        <li v-for="link in PAGE_LINKS" :key="link.routeName">
          <RouterLink :to="{ name: link.routeName }" class="home__index-link">
            {{ link.label }}
          </RouterLink>
        </li>
      </ul>
    </section>
  </div>
</template>

<script setup>
/**
 * 首页（规划文档 §4.6 P-02，模板 T1）
 * -------------------------------------------------
 * 静态内容页，不包含任何数据请求：
 * - Hero（Display 大标题 + 说明 + 主 CTA）；
 * - 4 个功能入口卡片（CSS Grid，18px 圆角，轻阴影）；
 * - 平台说明（阅读式排版，正文待补充）；
 * - 页面索引（胶囊链接）。
 */
import { RouterLink, useRouter } from 'vue-router'
import { ArrowUpRight, Briefcase, FileText, GraduationCap, LayoutDashboard } from 'lucide-vue-next'

import SectionHeader from '@/components/common/SectionHeader.vue'
import { NAV_GROUPS } from '@/constants/nav'
import HomeHighlights from './components/HomeHighlights.vue'

const router = useRouter()

/** 功能入口：只引用 README 已明确的模块，不附加未确认的业务规则 */
const FEATURES = [
  {
    routeName: 'dashboard',
    title: '数据仪表盘',
    description: '查看岗位类型、技能需求与目标人群分布，全部为聚合统计。',
    icon: LayoutDashboard,
  },
  {
    routeName: 'study-plan',
    title: '学习规划',
    description: '按技能缺口制定学习计划，管理任务与进度。',
    icon: GraduationCap,
  },
  {
    routeName: 'job-report',
    title: '求职报告',
    description: '按目标方向生成能力匹配报告，查看差距与行动建议。',
    icon: Briefcase,
  },
  {
    routeName: 'resume-layout',
    title: '简历排版',
    description: '确认资料、选择模板，预览并导出简历。',
    icon: FileText,
  },
]

/** 页面索引：直接由导航常量派生，避免两处维护 */
const PAGE_LINKS = NAV_GROUPS.flatMap((group) => group.items)
</script>

<style scoped>
.home {
  /* 首页是编辑式页面，区块之间留白更大（§3.4：48–80px） */
  gap: var(--space-8);
  padding-top: var(--space-8);
}

.home__hero {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  max-width: 860px;
}

.home__eyebrow {
  font-size: 13px;
  line-height: 18px;
  letter-spacing: 0.02em;
  color: var(--color-label-tertiary);
}

.home__title {
  color: var(--color-label);
  /* 中文长标题适当收紧字号，避免撑满视口 */
  font-size: clamp(34px, 4.2vw, 56px);
}

.home__lead {
  max-width: 680px;
  font-size: 17px;
  line-height: 25px;
  color: var(--color-label-secondary);
}

.home__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-3);
}

.home__note {
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.home__feature {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  border-radius: var(--radius-card);
  background-color: var(--color-surface);
  box-shadow: var(--shadow-1);
  transition:
    transform var(--duration-fast) var(--ease-standard),
    box-shadow var(--duration-base) var(--ease-standard);
}

.home__feature:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-2);
}

.home__feature:active {
  transform: scale(0.98);
}

.home__feature-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 9%, transparent);
}

.home__feature-title {
  margin-top: var(--space-1);
  font-size: 17px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.home__feature-description {
  flex: 1;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.home__feature-more {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: var(--space-2);
  font-size: 13px;
  color: var(--color-accent);
}

.home__editorial-body {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  max-width: 760px;
  padding: var(--space-5);
  font-size: 15px;
  line-height: 25px;
  color: var(--color-label-secondary);
}

.home__todo {
  font-size: 13px;
  color: var(--color-label-tertiary);
}

.home__index {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.home__index-link {
  display: inline-flex;
  align-items: center;
  height: 32px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  font-size: 13px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
  transition:
    background-color var(--duration-fast) var(--ease-standard),
    color var(--duration-fast) var(--ease-standard),
    transform var(--duration-fast) var(--ease-standard);
}

.home__index-link:hover {
  background-color: var(--color-fill);
  color: var(--color-label);
}

.home__index-link:active {
  transform: scale(0.98);
}

.home__section {
  display: flex;
  flex-direction: column;
}

@media (max-width: 767px) {
  .home {
    gap: var(--space-6);
    padding-top: var(--space-5);
  }

  .home__actions {
    flex-direction: column;
    align-items: flex-start;
  }

  .home__editorial-body {
    padding: var(--space-4);
  }
}
</style>
