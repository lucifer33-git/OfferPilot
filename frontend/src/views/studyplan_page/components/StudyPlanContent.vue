<template>
  <div class="studyplan-content">
    <!-- 我的学习计划 -->
    <section class="studyplan-content__section">
      <SectionHeader
        title="我的学习计划"
        description="共 {{ plansTotal }} 个计划，按进度跟踪；点击进入计划详情。"
      />

      <div v-if="plansLoading" class="surface-card studyplan-content__state">
        <el-skeleton :rows="4" animated />
      </div>

      <div v-else-if="plansError" class="surface-card studyplan-content__state">
        <el-result icon="warning" title="计划加载失败" :sub-title="plansError">
          <template #extra>
            <el-button type="primary" @click="loadPlans">重试</el-button>
          </template>
        </el-result>
      </div>

      <div v-else-if="!plans.length" class="surface-card studyplan-content__state">
        <EmptyState
          title="还没有学习计划"
          description="当前为空态场景；切换「正常」后可看到 10 个样本计划。"
          :icon="ListChecks"
        />
      </div>

      <template v-else>
        <ul class="studyplan-content__plans">
          <li v-for="plan in plans" :key="plan.id">
            <RouterLink
              class="surface-card studyplan-content__plan"
              :to="{ name: 'study-plan-detail', params: { id: plan.id } }"
            >
              <div class="studyplan-content__plan-head">
                <p class="studyplan-content__plan-title">{{ plan.title }}</p>
                <span class="studyplan-content__status">{{ plan.status }}</span>
              </div>
              <p class="studyplan-content__plan-goal">{{ plan.goal }}</p>
              <el-progress
                :percentage="plan.progress"
                :stroke-width="6"
                :show-text="false"
                class="studyplan-content__progress"
              />
              <div class="studyplan-content__plan-foot">
                <span>任务 {{ plan.tasksDone }}/{{ plan.tasksTotal }}</span>
                <span>截止 {{ plan.dueDate }}</span>
              </div>
            </RouterLink>
          </li>
        </ul>

        <div class="studyplan-content__pagination">
          <span class="studyplan-content__count">共 {{ plansTotal }} 条</span>
          <el-pagination
            v-if="plansTotal > PLAN_PAGE_SIZE"
            background
            layout="prev, pager, next"
            :current-page="planPage"
            :page-size="PLAN_PAGE_SIZE"
            :total="plansTotal"
            @current-change="handlePlanPage"
          />
        </div>
      </template>
    </section>

    <!-- 学习资源（独立组件，自管筛选与分页） -->
    <StudyResourceList />
  </div>
</template>

<script setup>
/**
 * 学习规划内容区
 * -------------------------------------------------
 * - 计划列表：分页 + 进度条，点击进入学习详情；
 * - 资源列表交由 StudyResourceList 渲染，各自维护四态。
 */
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { ListChecks } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getStudyPlans } from '@/api/resources'
import { useAsyncData } from '@/composables/useAsyncData'
import StudyResourceList from './StudyResourceList.vue'

const PLAN_PAGE_SIZE = 5

const planPage = ref(1)
const { data, loading: plansLoading, error: plansError, load } = useAsyncData(
  (params) => getStudyPlans(params),
  null,
)
const plans = computed(() => data.value?.list || [])
const plansTotal = computed(() => data.value?.total || 0)

function loadPlans() {
  load({ page: planPage.value, pageSize: PLAN_PAGE_SIZE })
}

function handlePlanPage(page) {
  planPage.value = page
  loadPlans()
}

onMounted(loadPlans)
</script>

<style scoped>
.studyplan-content {
  display: flex;
  flex-direction: column;
  gap: var(--space-7);
}

.studyplan-content__section {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.studyplan-content__state {
  padding: var(--space-3);
}

.studyplan-content__plans {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.studyplan-content__plan {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: var(--space-3);
  color: inherit;
}

.studyplan-content__plan-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-2);
}

.studyplan-content__plan-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--color-label);
}

.studyplan-content__status {
  flex-shrink: 0;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.studyplan-content__plan-goal {
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.studyplan-content__progress {
  margin-top: 2px;
}

.studyplan-content__plan-foot {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.studyplan-content__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding-top: var(--space-2);
  border-top: 1px solid var(--color-separator);
}

.studyplan-content__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .studyplan-content__plans {
    grid-template-columns: 1fr;
  }
}
</style>
