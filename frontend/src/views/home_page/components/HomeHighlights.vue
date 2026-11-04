<template>
  <section class="home-highlights">
    <SectionHeader
      title="今日概览"
      description="来自本地样本：岗位、资源与社区数据，用于预览真实信息密度。"
    />

    <!-- 加载态：骨架屏，4 个指标 + 2 行岗位 -->
    <div v-if="loading" class="surface-card home-highlights__state">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态：展示原因并允许重试 -->
    <div v-else-if="error" class="surface-card home-highlights__state">
      <el-result icon="warning" title="数据加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <!-- 空态 -->
    <div v-else-if="isEmpty" class="surface-card home-highlights__state">
      <EmptyState
        title="暂无推荐数据"
        description="当前为空态场景，可稍后重试查看样本数据。"
      />
    </div>

    <template v-else>
      <!-- 指标：4 列 Grid，移动端两列 -->
      <dl class="home-highlights__stats">
        <div v-for="stat in data.stats" :key="stat.key" class="surface-card home-highlights__stat">
          <dt class="home-highlights__stat-label">{{ stat.label }}</dt>
          <dd class="home-highlights__stat-value">
            {{ stat.value }}<span class="home-highlights__stat-suffix">{{ stat.suffix }}</span>
          </dd>
        </div>
      </dl>

      <p class="home-highlights__notice">{{ data.notice }}</p>

      <!-- 推荐岗位：每条可进入详情 -->
      <ul class="home-highlights__jobs">
        <li v-for="job in data.recommendedJobs" :key="job.id">
          <RouterLink
            class="surface-card home-highlights__job"
            :to="{ name: 'dashboard-detail', params: { id: job.id } }"
          >
            <div class="home-highlights__job-main">
              <p class="home-highlights__job-title">{{ job.title }}</p>
              <p class="home-highlights__job-meta">{{ job.company }} · {{ job.location }}</p>
            </div>
            <div class="home-highlights__job-side">
              <span class="home-highlights__job-salary">{{ job.salary }}</span>
              <span class="home-highlights__job-tags">
                <span v-for="tag in job.tags" :key="tag" class="home-highlights__tag">{{ tag }}</span>
              </span>
            </div>
            <ArrowUpRight :size="16" class="home-highlights__job-arrow" />
          </RouterLink>
        </li>
      </ul>
    </template>
  </section>
</template>

<script setup>
/**
 * 首页数据概览
 * -------------------------------------------------
 * 从 /api/home 拉取指标与推荐岗位；覆盖 loading / error / empty / normal 四态。
 * 抽成独立组件，避免首页主文件超过 300 行。
 */
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import { ArrowUpRight } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getHome } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'

const { data, loading, error, load } = useAsyncData(getHome, null)

const isEmpty = computed(() => {
  if (!data.value) return true
  return !data.value.stats?.length && !data.value.recommendedJobs?.length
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
}

.home-highlights__stat-suffix {
  margin-left: 2px;
  font-size: 12px;
  font-weight: 400;
  color: var(--color-label-tertiary);
}

.home-highlights__notice {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.home-highlights__jobs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.home-highlights__job {
  position: relative;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3);
  color: inherit;
  transition:
    box-shadow var(--duration-fast) var(--ease-standard),
    transform var(--duration-fast) var(--ease-standard);
}

.home-highlights__job:hover {
  box-shadow: var(--shadow-2);
  transform: translateY(-1px);
}

.home-highlights__job-main {
  min-width: 0;
}

.home-highlights__job-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.home-highlights__job-meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.home-highlights__job-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  flex-shrink: 0;
}

.home-highlights__job-salary {
  font-size: 12px;
  color: var(--color-accent);
}

.home-highlights__tag {
  display: inline-block;
  margin-left: 4px;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.home-highlights__job-arrow {
  position: absolute;
  top: var(--space-3);
  right: var(--space-3);
  color: var(--color-label-tertiary);
  opacity: 0;
  transition: opacity var(--duration-fast) var(--ease-standard);
}

.home-highlights__job:hover .home-highlights__job-arrow {
  opacity: 1;
}

@media (max-width: 991px) {
  .home-highlights__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .home-highlights__jobs {
    grid-template-columns: 1fr;
  }
}
</style>
