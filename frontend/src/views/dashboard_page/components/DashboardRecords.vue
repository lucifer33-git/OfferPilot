<template>
  <div>
    <ul class="records">
      <li v-for="record in records" :key="record.id">
        <RouterLink
          class="records__item"
          :to="{ name: 'dashboard-detail', params: { id: record.id } }"
        >
          <div class="records__head">
            <span v-if="record.category" class="records__category">{{ record.category }}</span>
            <span class="records__company">{{ record.company }}</span>
            <span v-if="record.heat !== null && record.heat !== undefined" class="records__heat">
              热度 {{ record.heat }}
            </span>
          </div>
          <p class="records__title">{{ record.title }}</p>
          <p class="records__summary">{{ record.summary }}</p>
          <div class="records__foot">
            <span class="records__tags">
              <span v-for="tag in record.tags" :key="tag" class="records__tag">{{ tag }}</span>
            </span>
            <span class="records__date">更新于 {{ record.updatedAt }}</span>
          </div>
        </RouterLink>
      </li>
    </ul>

    <div class="records__pagination">
      <span class="records__count">共 {{ total }} 条</span>
      <el-pagination
        v-if="total > pageSize"
        background
        layout="prev, pager, next"
        :current-page="page"
        :page-size="pageSize"
        :total="total"
        @current-change="$emit('page-change', $event)"
      />
    </div>
  </div>
</template>

<script setup>
/**
 * 看板记录列表 + 分页
 * 抽成独立组件，控制父页面体积；数据由 DashboardView 获取后传入。
 */
import { RouterLink } from 'vue-router'

defineProps({
  records: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 5 },
})

defineEmits(['page-change'])
</script>

<style scoped>
.records {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: var(--space-3) 0 0;
  padding: 0;
  list-style: none;
}

.records__item {
  display: block;
  padding: var(--space-3);
  /* 外层是 18px 卡片，内层行与卡片边缘间距 ≥16px，按嵌套公式收至 2px */
  border-radius: var(--radius-nested-card-lg);
  color: inherit;
  background-color: var(--color-fill-secondary);
  transition:
    background-color var(--duration-fast) var(--ease-standard),
    transform var(--duration-fast) var(--ease-standard);
}

.records__item:active {
  transform: scale(0.98);
}

.records__item:hover {
  background-color: var(--color-fill);
}

.records__head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.records__category {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.records__company {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.records__heat {
  margin-left: auto;
  flex-shrink: 0;
}

.records__title {
  margin-top: var(--space-2);
  font-size: 16px;
  font-weight: 600;
  line-height: 24px;
  color: var(--color-label);
}

.records__summary {
  display: -webkit-box;
  margin-top: 2px;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.records__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-2);
  font-size: 12px;
}

.records__tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
}

.records__tag {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  color: var(--color-label-secondary);
  background-color: var(--color-surface);
}

.records__date {
  margin-left: auto;
  color: var(--color-label-tertiary);
}

.records__pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-top: var(--space-4);
  padding-top: 0;
}

.records__count {
  font-size: 12px;
  color: var(--color-label-tertiary);
}
</style>
