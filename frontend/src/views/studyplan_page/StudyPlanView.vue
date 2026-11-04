<template>
  <div class="page">
    <PageTitle title="学习规划" description="管理学习计划，检索课程、技能与岗位相关资源（本地样本数据）。">
      <template #actions>
        <!-- TODO: 新建计划的字段与流程待确认（§10.4）；操作本身需要登录 -->
        <el-tooltip content="创建流程待确认（需登录）" placement="top">
          <el-button type="primary" @click="handleCreate">
            <Plus :size="16" />
            新建计划
          </el-button>
        </el-tooltip>
      </template>
    </PageTitle>

    <!-- 计划与资源：数据加载、筛选、分页都在内容组件内 -->
    <StudyPlanContent />
  </div>
</template>

<script setup>
/**
 * 学习规划（规划文档 §4.6 P-05，模板 T2）
 * -------------------------------------------------
 * 结构：计划分组卡片 + 资源检索区 + 资源列表。
 * 数据来自 DEV mock；计划与资源的 loading / error / empty 由子组件维护。
 */
import { Plus } from 'lucide-vue-next'

import PageTitle from '@/components/common/PageTitle.vue'
import StudyPlanContent from './components/StudyPlanContent.vue'
import { useAuthGuard } from '@/composables/useAuthGuard'

const { requireAuth } = useAuthGuard()

/** 新建计划：需要登录；已登录时提示创建流程待确认 */
function handleCreate() {
  requireAuth(() => ElMessage.info('新建计划流程待确认'))
}
</script>
