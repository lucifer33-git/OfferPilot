<template>
  <el-dialog
    v-model="visible"
    width="520px"
    align-center
    append-to-body
    class="changelog"
    :show-close="false"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
    @closed="handleClosed"
  >
    <template #header>
      <div class="changelog__header">
        <div class="changelog__heading">
          <p class="changelog__eyebrow">更新日志</p>
          <h2 class="changelog__title">版本 {{ release?.version }}</h2>
          <p v-if="release?.title" class="changelog__subtitle">{{ release.title }}</p>
        </div>
        <span v-if="releaseDate" class="changelog__date">{{ releaseDate }}</span>
      </div>
    </template>

    <ul v-if="release?.entries?.length" class="changelog__entries">
      <li v-for="(entry, index) in release.entries" :key="index" class="changelog__entry">
        <span class="changelog__tag" :class="`changelog__tag--${entry.type}`">
          {{ entry.typeLabel }}
        </span>
        <span class="changelog__text">{{ entry.text }}</span>
      </li>
    </ul>

    <template #footer>
      <el-button type="primary" @click="handleAcknowledge">知道了</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * 更新日志弹窗
 * -------------------------------------------------
 * - 挂载后请求 `GET /api/v1/changelog`，公开接口，访客同样可见；
 * - 只有 `latest_version` 与本地已读版本不同才弹一次，展示该版本全部条目；
 * - 版本号、日期与条目全部来自接口，前端不写死内容；
 * - 接口失败静默忽略，不弹窗、不报错、不阻塞页面。
 */
import { computed, onMounted, ref } from 'vue'

import {
  fetchChangelog,
  formatReleaseDate,
  markChangelogVersionRead,
  shouldShowChangelog,
} from '@/api/changelog'

const visible = ref(false)
const release = ref(null)

const releaseDate = computed(() => formatReleaseDate(release.value?.releasedAt))

onMounted(async () => {
  try {
    const data = await fetchChangelog()
    if (!data.latest || !shouldShowChangelog(data.latestVersion)) return
    release.value = data.latest
    visible.value = true
  } catch {
    // 更新日志属于增强信息：接口不可用时保持静默，不影响任何主流程
  }
})

function handleAcknowledge() {
  visible.value = false
}

/** 弹层真正关闭后再写入已读版本，确保「同一版本只弹一次」 */
function handleClosed() {
  markChangelogVersionRead(release.value?.version)
}
</script>

<style scoped>
.changelog__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.changelog__heading {
  min-width: 0;
}

.changelog__eyebrow {
  font-size: 12px;
  line-height: 18px;
  letter-spacing: 0.02em;
  color: var(--color-label-tertiary);
}

.changelog__title {
  margin-top: 2px;
  font-family: var(--font-display);
  font-size: 22px;
  line-height: 28px;
  font-weight: 600;
  color: var(--color-label);
}

.changelog__subtitle {
  margin-top: 4px;
  font-size: 13px;
  line-height: 19px;
  color: var(--color-label-secondary);
}

.changelog__date {
  flex-shrink: 0;
  padding-top: 4px;
  font-size: 12px;
  color: var(--color-label-tertiary);
  font-variant-numeric: tabular-nums;
}

.changelog__entries {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.changelog__entry {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
  padding: var(--space-2) 0;
}

.changelog__entry + .changelog__entry {
  border-top: 1px solid var(--color-separator);
}

/* 类型标签：颜色全部取自语义令牌，夜间模式自动跟随 */
.changelog__tag {
  flex-shrink: 0;
  min-width: 52px;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  line-height: 18px;
  font-weight: 500;
  text-align: center;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.changelog__tag--feature {
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 12%, transparent);
}

.changelog__tag--fix {
  color: var(--color-danger);
  background-color: color-mix(in srgb, var(--color-danger) 12%, transparent);
}

.changelog__tag--improvement {
  color: var(--color-success);
  background-color: color-mix(in srgb, var(--color-success) 12%, transparent);
}

.changelog__text {
  min-width: 0;
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label);
  overflow-wrap: anywhere;
}

@media (max-width: 767px) {
  .changelog__header {
    flex-direction: column;
    gap: 2px;
  }

  .changelog__date {
    padding-top: 0;
  }
}
</style>
