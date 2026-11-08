<template>
  <section class="home-highlights">
    <SectionHeader
      title="岗位市场概览"
      description="指标与来源来自公开岗位样本；仅呈现聚合统计，不展示单条岗位或公司。"
    />

    <!-- 加载态：骨架屏 -->
    <div v-if="loading" class="surface-card home-highlights__state">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态：数据源不可用，明确区别于「暂无数据」 -->
    <div v-else-if="error" class="surface-card home-highlights__state">
      <el-result icon="warning" title="数据源不可用" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <!-- 空态：接口成功但没有返回指标 -->
    <div v-else-if="isEmpty" class="surface-card home-highlights__state">
      <EmptyState
        title="暂无统计数据"
        description="数据源已连接，但当前没有返回指标；可稍后重试。"
      />
    </div>

    <template v-else>
      <!-- 指标：4 列 Grid，移动端两列 -->
      <dl class="home-highlights__stats">
        <div v-for="stat in stats" :key="stat.key" class="surface-card home-highlights__stat">
          <dt class="home-highlights__stat-label">{{ stat.label }}</dt>
          <dd class="home-highlights__stat-value">
            {{ stat.value }}<span class="home-highlights__stat-suffix">{{ stat.suffix }}</span>
          </dd>
        </div>
      </dl>

      <!-- 技能缺口：只看聚合需求，不出现任何职位名称 -->
      <div v-if="skills.length" class="home-highlights__gaps">
        <SectionHeader
          title="当前最缺的技能"
          description="按岗位样本中提及该技能的占比排序，可作为学习优先级参考。"
        />
        <ul class="home-highlights__skills">
          <li v-for="(skill, index) in skills" :key="skill.key" class="surface-card home-highlights__skill">
            <div class="home-highlights__skill-head">
              <span class="home-highlights__rank">{{ String(index + 1).padStart(2, '0') }}</span>
              <span class="home-highlights__skill-name">{{ skill.key }}</span>
              <span class="home-highlights__skill-ratio">{{ ratioText(skill) }}</span>
            </div>
            <div class="home-highlights__track" role="presentation">
              <span class="home-highlights__bar" :style="{ width: barWidth(skill) }" />
            </div>
            <p class="home-highlights__skill-meta">{{ skill.jobCount == null ? '数据待更新' : `${skill.jobCount.toLocaleString('zh-CN')} 个岗位提及该技能要求` }}</p>
          </li>
        </ul>
      </div>

      <!-- 数据来源条：样本量与口径透明化 -->
      <DataSourceBar :source="marketMeta" />
    </template>
  </section>
</template>

<script setup>
/**
 * 首页 · 市场概览与技能缺口
 * -------------------------------------------------
 * 数据来自 `GET /dashboard` 的聚合字段，首页不展示任何单条岗位、公司或详情入口。
 * - 指标缺失显示「数据待更新」，薪资缺失显示「来源未公开」；
 * - 技能缺口取 `breakdowns.skill` 前 8 项，占比直接读接口 ratio；
 * - 维度未声明或分组为空时不渲染技能区块，避免空壳。
 */
import { computed, onMounted } from 'vue'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import DataSourceBar from '@/views/dashboard_page/components/DataSourceBar.vue'
import { getMarketOverview } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'

const { data, loading, error, load } = useAsyncData(getMarketOverview, null)

const marketMeta = computed(() => data.value?.marketMeta || null)

/** 只有 market_meta.dimensions 声明 skill 且分组非空时才展示 */
const skills = computed(() => {
  const dimensions = Array.isArray(marketMeta.value?.dimensions) ? marketMeta.value.dimensions : []
  if (!dimensions.includes('skill')) return []
  const list = data.value?.breakdowns?.skill
  return Array.isArray(list) ? list.slice(0, 8) : []
})

/** 指标：数值缺失显示「数据待更新」，薪资缺失显示「来源未公开」 */
const stats = computed(() => {
  const metrics = data.value?.metrics || {}
  return [
    { key: 'jobs', label: '在招岗位', value: countText(metrics.publishedJobs), suffix: '个' },
    { key: 'cities', label: '覆盖城市', value: countText(metrics.cities), suffix: '个' },
    { key: 'skills', label: '技能标签', value: countText(metrics.skills), suffix: '个' },
    {
      key: 'salary',
      label: '平均薪资',
      value: metrics.averageSalary == null ? '来源未公开' : Math.round(metrics.averageSalary / 1000),
      suffix: metrics.averageSalary == null ? '' : 'K',
    },
  ]
})

function countText(value) {
  return value == null ? '数据待更新' : value.toLocaleString('zh-CN')
}

function ratioText(skill) {
  return skill.ratio === null ? '占比未提供' : `${(skill.ratio * 100).toFixed(1)}%`
}

function barWidth(skill) {
  if (skill.ratio === null) return '0%'
  return `${Math.min(Math.max(skill.ratio, 0), 1) * 100}%`
}

const isEmpty = computed(() => {
  if (!data.value) return true
  return !data.value.metrics && !skills.value.length
})

onMounted(load)
</script>

<style scoped>
.home-highlights {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.home-highlights__state {
  padding: var(--space-3);
}

.home-highlights__stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-3);
  margin: 0;
}

.home-highlights__stat {
  padding: var(--space-3);
}

.home-highlights__stat-label {
  font-size: 13px;
  color: var(--color-label-secondary);
}

.home-highlights__stat-value {
  margin: var(--space-1) 0 0;
  font-size: 28px;
  line-height: 36px;
  font-weight: 600;
  color: var(--color-label);
  overflow-wrap: anywhere;
}

.home-highlights__stat-suffix {
  margin-left: 2px;
  font-size: 12px;
  font-weight: 400;
  color: var(--color-label-tertiary);
}

.home-highlights__gaps {
  display: flex;
  flex-direction: column;
}

.home-highlights__skills {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.home-highlights__skill {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: var(--space-2) var(--space-3);
}

.home-highlights__skill-head {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
}

.home-highlights__rank {
  flex-shrink: 0;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  color: var(--color-label-tertiary);
}

.home-highlights__skill-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.home-highlights__skill-ratio {
  flex-shrink: 0;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--color-label-secondary);
}

.home-highlights__track {
  height: 4px;
  border-radius: var(--radius-pill);
  background-color: var(--color-fill-secondary);
  overflow: hidden;
}

.home-highlights__bar {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background-color: color-mix(in srgb, var(--color-accent) 55%, transparent);
}

.home-highlights__skill-meta {
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .home-highlights__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .home-highlights__skills {
    grid-template-columns: 1fr;
  }
}
</style>
