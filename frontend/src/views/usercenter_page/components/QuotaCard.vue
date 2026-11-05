<template>
  <section class="surface-card quota">
    <div class="quota__main">
      <p class="quota__title">
        <span class="quota__badge">上财专属</span>
        {{ quota?.label || '上财专属免费额度' }}
      </p>
      <p class="quota__note">{{ quota?.note || '额度信息暂不可用，请稍后刷新。' }}</p>
    </div>

    <!-- 无额度数据时显示「未知」，不显示 0 -->
    <div class="quota__value">
      <template v-if="quota && quota.remaining !== undefined && quota.remaining !== null">
        <span class="quota__remaining">{{ quota.remaining }}</span>
        <span v-if="quota.total" class="quota__total">
          / {{ quota.total }} {{ quota.unit || '次' }}
        </span>
        <span v-else class="quota__total">{{ quota.unit || '次' }}可用</span>
      </template>
      <span v-else class="quota__unknown">额度未知</span>
    </div>
  </section>
</template>

<script setup>
/**
 * 上财专属免费额度卡
 * -------------------------------------------------
 * 数据来自 mock 个人中心接口的 quota 字段；缺省时展示「额度未知」。
 * MVP 只展示剩余次数，不做积分流水、充值或扣减逻辑。
 */
defineProps({
  quota: { type: Object, default: null },
})
</script>

<style scoped>
.quota {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
}

.quota__main {
  flex: 1;
  min-width: 0;
}

.quota__title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.quota__badge {
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 500;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.quota__note {
  margin-top: 2px;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.quota__value {
  flex-shrink: 0;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.quota__remaining {
  font-size: 24px;
  font-weight: 600;
  color: var(--color-accent);
}

.quota__total {
  margin-left: 2px;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.quota__unknown {
  font-size: 13px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .quota {
    align-items: flex-start;
    flex-direction: column;
    gap: var(--space-2);
  }

  .quota__value {
    text-align: left;
  }
}
</style>
