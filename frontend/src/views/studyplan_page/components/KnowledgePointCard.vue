<template>
  <article class="kp-card">
    <header class="kp-card__head">
      <h3 class="kp-card__title" data-test="kp-title">{{ point.title }}</h3>
      <span
        class="kp-card__tag"
        :class="`kp-card__tag--${point.category}`"
        data-test="kp-category"
      >
        {{ point.categoryLabel }}
      </span>
    </header>

    <!-- 总结、要点与练习题都可能含 Markdown / LaTeX，统一交给 MarkdownView 渲染 -->
    <div v-if="point.summary" class="kp-card__summary">
      <MarkdownView :source="point.summary" dense />
    </div>
    <p v-else class="kp-card__summary kp-card__summary--empty">该知识点暂未生成总结。</p>

    <p v-if="point.needsRebuild" class="kp-card__rebuild" data-test="kp-rebuild">
      该知识点来自旧版学习计划，缺少具体要点与练习，建议重新生成学习计划。
    </p>

    <!-- 要点列表默认折叠，避免一屏堆满文字 -->
    <div v-if="point.keyPoints.length" class="kp-card__points">
      <button
        type="button"
        class="kp-card__toggle"
        data-test="points-toggle"
        :aria-expanded="pointsOpen ? 'true' : 'false'"
        @click="pointsOpen = !pointsOpen"
      >
        <span>要点总结 · {{ point.keyPoints.length }} 条</span>
        <ChevronDown :size="14" class="kp-card__chevron" :class="{ 'is-open': pointsOpen }" />
      </button>
      <ul v-show="pointsOpen" class="kp-card__point-list">
        <li v-for="(item, index) in point.keyPoints" :key="index">
          <MarkdownView :source="item" dense />
        </li>
      </ul>
    </div>

    <section v-if="point.exercises.length" class="kp-card__exercises">
      <p class="kp-card__exercise-head">练习 · {{ point.exercises.length }} 题</p>

      <article
        v-for="(exercise, index) in point.exercises"
        :key="index"
        class="kp-card__exercise"
      >
        <div class="kp-card__exercise-head-row">
          <span class="kp-card__exercise-index">Q{{ index + 1 }}</span>
          <div class="kp-card__question">
            <MarkdownView :source="exercise.question" dense />
          </div>
          <span class="kp-card__difficulty" :class="`kp-card__difficulty--${exercise.difficulty}`">
            {{ exercise.difficultyLabel }}
          </span>
        </div>

        <button
          type="button"
          class="kp-card__answer-toggle"
          data-test="answer-toggle"
          :aria-expanded="isAnswerOpen(index) ? 'true' : 'false'"
          @click="toggleAnswer(index)"
        >
          {{ isAnswerOpen(index) ? '收起答案解析' : '查看答案解析' }}
        </button>

        <div v-show="isAnswerOpen(index)" class="kp-card__answer" data-test="answer-panel">
          <p class="kp-card__answer-label">参考答案</p>
          <div class="kp-card__answer-text">
            <MarkdownView :source="exercise.answer" dense />
          </div>
          <p class="kp-card__answer-label">解析</p>
          <div class="kp-card__answer-text">
            <MarkdownView :source="exercise.explanation" dense />
          </div>
        </div>
      </article>
    </section>

    <p v-else class="kp-card__empty">该知识点暂无练习题。</p>

    <p v-if="point.sourceHint" class="kp-card__source">参考：{{ point.sourceHint }}</p>
  </article>
</template>

<script setup>
/**
 * 知识点卡片
 * -------------------------------------------------
 * 展示单个知识点：标题 + 类型标签 + 总结 + 可折叠要点 + 练习题。
 * 练习题答案默认折叠，点击“查看答案解析”展开，再次点击收起。
 * 旧数据（只有 description、没有 key_points/exercises）由 api 层归一化，
 * 这里只消费归一化后的结构，不直接依赖后端字段命名。
 */
import { ref } from 'vue'
import { ChevronDown } from 'lucide-vue-next'

import MarkdownView from '@/components/common/MarkdownView.vue'

const props = defineProps({
  point: {
    type: Object,
    required: true,
  },
})

/** 要点列表是否展开 */
const pointsOpen = ref(false)
/** 已展开答案的练习下标集合 */
const openedAnswers = ref([])

function isAnswerOpen(index) {
  return openedAnswers.value.includes(index)
}

function toggleAnswer(index) {
  if (isAnswerOpen(index)) {
    openedAnswers.value = openedAnswers.value.filter((item) => item !== index)
    return
  }
  openedAnswers.value = [...openedAnswers.value, index]
}
</script>

<style scoped>
.kp-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3);
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-control);
  background-color: var(--color-surface);
}

.kp-card__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-2);
}

.kp-card__title {
  font-size: 15px;
  font-weight: 600;
  line-height: 22px;
  color: var(--color-label);
}

.kp-card__tag {
  flex-shrink: 0;
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 16px;
  font-weight: 500;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 12%, transparent);
}

/* 五类知识点使用现有主题色阶区分，不引入新色板 */
.kp-card__tag--method {
  color: var(--color-success);
  background-color: color-mix(in srgb, var(--color-success) 12%, transparent);
}

.kp-card__tag--calculation {
  color: var(--color-info);
  background-color: color-mix(in srgb, var(--color-info) 14%, transparent);
}

.kp-card__tag--application {
  color: var(--color-warning);
  background-color: color-mix(in srgb, var(--color-warning) 12%, transparent);
}

.kp-card__tag--common_error {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 12%, transparent);
}

.kp-card__summary {
  font-size: 13px;
  line-height: 21px;
  color: var(--color-label-secondary);
}

.kp-card__summary--empty {
  color: var(--color-label-tertiary);
}

.kp-card__rebuild {
  padding: 6px 8px;
  border-radius: var(--radius-control);
  font-size: 12px;
  line-height: 18px;
  color: var(--color-warning);
  background-color: color-mix(in srgb, var(--color-warning) 12%, transparent);
}

.kp-card__toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0;
  border: 0;
  background: transparent;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-accent);
  cursor: pointer;
}

.kp-card__chevron {
  transition: transform 0.15s ease;
}

.kp-card__chevron.is-open {
  transform: rotate(180deg);
}

.kp-card__point-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 6px 0 0;
  padding-left: var(--space-4);
  list-style: disc;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.kp-card__exercises {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding-top: var(--space-2);
  border-top: 1px solid var(--color-separator);
}

.kp-card__exercise-head {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-label);
}

.kp-card__exercise {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: var(--space-2);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.kp-card__exercise-head-row {
  display: flex;
  align-items: flex-start;
  gap: 6px;
}

.kp-card__exercise-index {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-accent);
}

.kp-card__question {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label);
}

.kp-card__difficulty {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 15px;
  color: var(--color-label-secondary);
  background-color: color-mix(in srgb, var(--color-label-secondary) 10%, transparent);
}

.kp-card__difficulty--medium {
  color: var(--color-warning);
  background-color: color-mix(in srgb, var(--color-warning) 12%, transparent);
}

.kp-card__difficulty--hard {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 12%, transparent);
}

.kp-card__answer-toggle {
  align-self: flex-start;
  padding: 0;
  border: 0;
  background: transparent;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-accent);
  cursor: pointer;
}

.kp-card__answer {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px;
  border-radius: var(--radius-control);
  background-color: var(--color-surface);
}

.kp-card__answer-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-label-tertiary);
}

.kp-card__answer-text {
  margin-bottom: 4px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.kp-card__empty {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.kp-card__source {
  font-size: 11px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .kp-card__head {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
}
</style>
