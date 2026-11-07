<template>
  <div class="page">
    <PageTitle
      title="学习规划"
      description="按技能差距生成周任务，并按目标岗位补充学习资源。"
    >
      <template #actions>
        <el-button type="primary" @click="handleCreate">
          <Plus :size="16" />
          新建计划
        </el-button>
      </template>
    </PageTitle>

    <!-- 计划与资源：数据加载、筛选、分页都在内容组件内 -->
    <StudyPlanContent ref="contentRef" />

    <el-dialog v-model="dialogVisible" title="新建学习计划" width="520px" append-to-body>
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="目标岗位" required>
          <el-autocomplete
            v-model="form.targetTitle"
            :fetch-suggestions="fetchJobSuggestions"
            placeholder="如：前端开发工程师（可直接输入，也可选常见校招岗位）"
            :maxlength="64"
            clearable
            class="studyplan__job-input"
          />
        </el-form-item>
        <el-form-item label="规划周期">
          <el-select v-model="form.horizonWeeks" class="studyplan__select">
            <el-option v-for="week in WEEK_OPTIONS" :key="week" :label="`${week} 周`" :value="week" />
          </el-select>
        </el-form-item>
        <el-form-item label="关注方向">
          <el-checkbox-group v-model="form.focus">
            <el-checkbox v-for="item in STUDY_FOCUS_OPTIONS" :key="item.value" :value="item.value">
              {{ item.label }}
            </el-checkbox>
          </el-checkbox-group>
        </el-form-item>
      </el-form>

      <p v-if="errorMessage" class="studyplan__error" role="alert">{{ errorMessage }}</p>
      <p class="studyplan__hint">创建计划会消耗额度；任务由后端按画像与目标岗位技能差距生成。</p>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">创建计划</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 学习规划（规划文档 §4.6 P-05，模板 T2）
 * -------------------------------------------------
 * 列表与任务走真实接口；创建为 POST /study-plans（201，消耗额度）。
 * 岗位选择器尚未发布，避免伪造选项；资源区已接学习资源接口。
 */
import { reactive, ref } from 'vue'
import { Plus } from 'lucide-vue-next'

import PageTitle from '@/components/common/PageTitle.vue'
import { isMockMode } from '@/api/market'
import {
  STUDY_FOCUS_OPTIONS,
  createStudyPlan,
  describeStudyError,
} from '@/api/studyPlans'
import { useAuthGuard } from '@/composables/useAuthGuard'
import StudyPlanContent from './components/StudyPlanContent.vue'

const WEEK_OPTIONS = [2, 4, 6, 8]
/** 常见校招岗位：只做输入联想，不限制用户自己填写的岗位名 */
const JOB_TITLE_SUGGESTIONS = [
  '前端开发工程师',
  '后端开发工程师',
  '全栈开发工程师',
  '数据分析师',
  '算法工程师',
  '测试开发工程师',
  '金融分析师',
  '会计 / 财务',
  '审计',
  '风险管理',
  '量化研究员',
]
const mockMode = isMockMode()
const { requireAuth } = useAuthGuard()

const contentRef = ref(null)
const dialogVisible = ref(false)
const submitting = ref(false)
const errorMessage = ref('')
const form = reactive({ targetTitle: '', horizonWeeks: 4, focus: ['SKILL_GAP'] })

/** 输入联想：空输入时给出全部候选，有关键词时按包含匹配过滤；仍允许自由输入 */
function fetchJobSuggestions(query, callback) {
  const keyword = String(query || '').trim()
  const matched = JOB_TITLE_SUGGESTIONS.filter((item) => !keyword || item.includes(keyword))
  callback(matched.map((value) => ({ value })))
}

function handleCreate() {
  requireAuth(() => {
    // DEV mock 下不提供创建能力；该分支与文案在生产构建中被剔除
    if (import.meta.env.DEV) {
      if (mockMode) {
        ElMessage.info('mock 模式未提供学习规划创建接口，请切换真实模式')
        return
      }
    }
    Object.assign(form, { targetTitle: '', horizonWeeks: 4, focus: ['SKILL_GAP'] })
    errorMessage.value = ''
    dialogVisible.value = true
  })
}

async function handleSubmit() {
  if (submitting.value) return
  errorMessage.value = ''
  if (!form.targetTitle.trim()) {
    errorMessage.value = '请填写目标岗位'
    return
  }

  submitting.value = true
  try {
    await createStudyPlan({
      target_job_title: form.targetTitle.trim(),
      horizon_weeks: form.horizonWeeks,
      focus: form.focus,
    })
    dialogVisible.value = false
    ElMessage.success('学习计划已创建')
    contentRef.value?.reload()
  } catch (error) {
    errorMessage.value = describeStudyError(error)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.studyplan__select {
  width: 200px;
}

.studyplan__job-input {
  width: 100%;
}

.studyplan__error {
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.studyplan__hint {
  margin-top: var(--space-1);
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  /* 390px 下计划选择器不再固定 200px，避免与标题挤在同一行溢出 */
  .studyplan__select {
    width: 100%;
  }
}
</style>
