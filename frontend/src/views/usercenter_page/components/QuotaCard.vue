<template>
  <section class="surface-card quota">
    <div class="quota__main">
      <p class="quota__title">
        <span class="quota__badge">公测福利</span>
        {{ quota?.label || '公测免费额度' }}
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

    <!-- 每日签到：北京时间一天一次，最多 +3 次、封顶 20 次 -->
    <div class="quota__checkin">
      <el-button
        size="small"
        round
        type="primary"
        :loading="submitting"
        :disabled="checkedInToday"
        @click="handleCheckIn"
      >
        {{ checkedInToday ? '今日已签到' : '签到领额度' }}
      </el-button>
      <p
        v-if="feedback"
        class="quota__feedback"
        :class="`quota__feedback--${feedbackTone}`"
        role="status"
      >
        {{ feedback }}
      </p>
    </div>
  </section>
</template>

<script setup>
/**
 * 公测免费额度卡 + 每日签到
 * -------------------------------------------------
 * 数据来自个人中心接口的 quota 字段；缺省时展示「额度未知」。
 * 「今日已签到」初值取接口 `quota.checkedInToday`（GET /users/me 的 checked_in_today），
 * 刷新后仍然置灰；本次会话内签到成功也会立即切换。
 */
import { computed, ref } from 'vue'

import { checkInQuota, describeCheckInError } from '@/api/quota'
import { useAuthGuard } from '@/composables/useAuthGuard'

const props = defineProps({
  quota: { type: Object, default: null },
})
const emit = defineEmits(['checked-in'])

const { requireAuth } = useAuthGuard()
const submitting = ref(false)
// 本次会话内签到成功后立即置灰；刷新后由接口字段 checked_in_today 兜底
const checkedInLocally = ref(false)
const checkedInToday = computed(
  () => props.quota?.checkedInToday === true || checkedInLocally.value,
)
const feedback = ref('')
const feedbackTone = ref('success')

function handleCheckIn() {
  requireAuth(runCheckIn)
}

async function runCheckIn() {
  if (submitting.value || checkedInToday.value) return
  submitting.value = true
  feedback.value = ''
  try {
    const result = await checkInQuota()
    if (result.alreadyCheckedIn) {
      checkedInLocally.value = true
      feedback.value = '今日已签到'
      feedbackTone.value = 'warning'
    } else if (result.capped) {
      checkedInLocally.value = true
      feedback.value = '额度已满，签到记录已保存，未增加额度'
      feedbackTone.value = 'warning'
    } else {
      checkedInLocally.value = true
      feedback.value = `签到成功，+${result.granted} 次`
      feedbackTone.value = 'success'
    }
    emit('checked-in', result)
  } catch (error) {
    feedback.value = describeCheckInError(error)
    feedbackTone.value =
      error?.code === 30015 || error?.code === 30016 ? 'warning' : 'danger'
  } finally {
    submitting.value = false
  }
}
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

.quota__checkin {
  display: flex;
  flex-shrink: 0;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.quota__feedback {
  max-width: 220px;
  font-size: 12px;
  line-height: 17px;
  text-align: right;
  color: var(--color-label-secondary);
  word-break: break-word;
}

.quota__feedback--success {
  color: var(--color-success);
}

.quota__feedback--warning {
  color: var(--color-warning);
}

.quota__feedback--danger {
  color: var(--color-danger);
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

  .quota__checkin {
    align-items: flex-start;
  }

  .quota__feedback {
    text-align: left;
  }
}
</style>
