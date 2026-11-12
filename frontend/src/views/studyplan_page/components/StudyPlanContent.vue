<template>
  <div class="studyplan-content">
    <!-- 我的学习计划 -->
    <section class="studyplan-content__section">
      <SectionHeader
        title="我的学习计划"
        :description="`共 ${plansTotal} 个计划，按进度跟踪；点击卡片在原地查看知识点。`"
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
          description="用右上角「新建计划」，按画像与目标岗位的技能差距生成知识点与练习。"
          :icon="ListChecks"
        />
      </div>

      <template v-else>
        <ul class="studyplan-content__plans">
          <li v-for="plan in plans" :key="plan.id">
            <button
              type="button"
              class="surface-card studyplan-content__plan"
              :class="{ 'is-active': selectedPlanId === plan.id }"
              @click="selectPlan(plan.id)"
            >
              <div class="studyplan-content__plan-head">
                <p class="studyplan-content__plan-title">{{ plan.title }}</p>
                <span
                  class="studyplan-content__status"
                  :class="{
                    'is-generating': plan.generating,
                    'is-failed': plan.failed,
                  }"
                >
                  {{ plan.status }}
                </span>
              </div>
              <p class="studyplan-content__plan-goal">{{ plan.goal }}</p>
              <el-progress
                :percentage="plan.progress"
                :stroke-width="6"
                :show-text="false"
                class="studyplan-content__progress"
              />
              <div class="studyplan-content__plan-foot">
                <span v-if="plan.generating">正在生成知识点…</span>
                <span v-else-if="plan.tasksTotal !== null">任务 {{ plan.tasksDone }}/{{ plan.tasksTotal }}</span>
                <span v-else>知识点明细见下方</span>
                <span>{{ plan.footNote }}</span>
              </div>
            </button>
          </li>
        </ul>

        <!-- 计划详情：原地展开，避免真实模式下把计划 id 传给岗位详情路由 -->
        <StudyPlanDetailPanel
          v-if="selectedPlanId"
          :plan-id="selectedPlanId"
          @updated="loadPlans"
          @rebuild="(title) => emit('rebuild', title)"
        />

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

    <!-- 学习资源：列表/详情/链接导入均走真实接口 -->
    <StudyResourceList />
  </div>
</template>

<script setup>
/**
 * 学习规划内容区
 * -------------------------------------------------
 * - 计划列表：GET /api/v1/study-plans（分页 + 进度条）；
 * - 点击卡片原地展开知识点（GET /study-plans/{id} + PATCH 任务状态）；
 * - 资源区按学习资源接口渲染，含筛选、分页、详情与链接导入。
 */
import { computed, onMounted, ref } from 'vue'
import { ListChecks } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { getStudyPlans } from '@/api/studyPlans'
import { useAsyncData } from '@/composables/useAsyncData'
import StudyPlanDetailPanel from './StudyPlanDetailPanel.vue'
import StudyResourceList from './StudyResourceList.vue'

const PLAN_PAGE_SIZE = 5
const emit = defineEmits(['rebuild'])

const planPage = ref(1)
const selectedPlanId = ref('')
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
  selectedPlanId.value = ''
  loadPlans()
}

/** 再次点击同一张卡片收起详情 */
function selectPlan(id) {
  selectedPlanId.value = selectedPlanId.value === id ? '' : id
}

onMounted(loadPlans)

/** 重新加载；传入 planId 时自动展开该计划（创建完成后定位到新计划） */
async function reload(planId = '') {
  await loadPlans()
  if (planId) selectedPlanId.value = planId
}

defineExpose({ reload })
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
  width: 100%;
  border: 1px solid var(--color-separator);
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.studyplan-content__plan:hover,
.studyplan-content__plan.is-active {
  border-color: var(--color-accent);
  box-shadow: var(--shadow-1);
}

.studyplan-content__note {
  padding: var(--space-3);
  border: 1px dashed var(--color-separator);
  border-radius: var(--radius-card);
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-tertiary);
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

.studyplan-content__status.is-generating {
  color: var(--color-primary);
  background-color: color-mix(in srgb, var(--color-primary) 10%, transparent);
}

.studyplan-content__status.is-failed {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 10%, transparent);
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
  margin-top: var(--space-3);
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
