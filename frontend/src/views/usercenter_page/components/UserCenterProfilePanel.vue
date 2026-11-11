<template>
  <!-- 资料：资料表单与账号安全同属个人中心「资料」层级 -->
  <template v-if="tab === '资料'">
    <section class="surface-card panel">
      <SectionHeader
        title="个人资料"
        description="资料读写走 GET/PATCH /api/v1/users/me；保存失败会保留当前输入。"
      />

      <el-form label-position="top" @submit.prevent>
        <div class="panel__form-row">
          <el-form-item label="昵称">
            <el-input v-model="form.nickname" placeholder="2–20 个字符" :maxlength="20" />
          </el-form-item>
          <el-form-item label="真实姓名">
            <el-input v-model="form.realName" placeholder="选填，用于简历抬头" :maxlength="20" />
          </el-form-item>
        </div>

        <div class="panel__form-row">
          <el-form-item label="学校">
            <!-- 学校由注册邀请码决定，只读展示；不用禁用输入框，避免被误解为「以后能开」 -->
            <div class="panel__readonly">
              <span class="panel__readonly-value">{{ profile.school || '未识别' }}</span>
              <span class="panel__readonly-hint">由注册邀请码决定，不可修改</span>
            </div>
          </el-form-item>
          <el-form-item label="专业">
            <el-input v-model="form.major" placeholder="如：经济统计学" :maxlength="64" />
          </el-form-item>
        </div>

        <div class="panel__form-row">
          <el-form-item label="学历">
            <el-select v-model="form.degree" placeholder="请选择">
              <el-option
                v-for="item in DEGREE_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="毕业年份">
            <el-input
              v-model="form.graduationYear"
              placeholder="如：2027"
              inputmode="numeric"
              :maxlength="4"
            />
          </el-form-item>
        </div>

        <div class="panel__form-row">
          <el-form-item label="城市" :error="cityError">
            <el-autocomplete
              v-model="form.city"
              class="panel__city"
              :fetch-suggestions="queryCities"
              placeholder="如：上海（输入后从下拉选择）"
              :maxlength="32"
              clearable
              @input="cityError = ''"
              @blur="checkCity"
            >
              <template #default="{ item }">
                <span>{{ item.value }}</span>
              </template>
            </el-autocomplete>
          </el-form-item>
          <el-form-item label="目标岗位">
            <el-input
              v-model="form.targetJobTitles"
              placeholder="最多 3 个，用顿号或逗号分隔"
              :maxlength="120"
            />
          </el-form-item>
        </div>
      </el-form>

      <p v-if="errorMessage" class="panel__error" role="alert">{{ errorMessage }}</p>

      <div class="panel__actions">
        <span class="panel__hint">
          <template v-if="profile.studentId">学号 {{ profile.studentId }} · </template>
          保存成功后会同步到简历生成的画像数据
        </span>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </div>
    </section>

    <!-- 账号安全：修改密码，与资料表单同一层级 -->
    <AccountSecurityPanel />
  </template>

  <!-- 通知 -->
  <section v-else class="surface-card panel">
    <SectionHeader
      title="通知"
      :description="`共 ${center.notifications.length} 条，含未读标记。`"
    />
    <EmptyState
      v-if="!center.notifications.length"
      class="panel__empty"
      title="暂无通知"
      description="报告生成、审核结果等消息会出现在这里。"
      :icon="Bell"
    />
    <ul v-else class="panel__notices">
      <li
        v-for="notice in center.notifications"
        :key="notice.id"
        class="panel__notice"
        :class="{ 'is-unread': !notice.read }"
      >
        <span class="panel__notice-dot" aria-hidden="true" />
        <div class="panel__notice-main">
          <p class="panel__notice-title">
            {{ notice.title }}
            <span class="panel__notice-type">{{ notice.type }}</span>
          </p>
          <p class="panel__notice-content">{{ notice.content }}</p>
        </div>
        <span class="panel__notice-time">{{ notice.time }}</span>
      </li>
    </ul>
  </section>
</template>

<script setup>
/**
 * 个人中心 · 资料 / 通知面板
 * -------------------------------------------------
 * 资料表单接 `GET/PATCH /api/v1/users/me`：
 * - 只提交与快照不同的字段（后端 StrictModel 禁止未知字段）；
 * - 保存成功 toast 并更新快照；失败保留用户输入并展示可读原因；
 * - mock 模式由 mocks/index.js 拦截同一路径，保持演示链路可跑。
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { Bell } from 'lucide-vue-next'

import { buildProfilePatch, parseJobTitles, updateMyProfile } from '@/api/profile'
import { getCities } from '@/api/meta'
import { filterCities, resolveCityName } from '@/utils/city'
import AccountSecurityPanel from './AccountSecurityPanel.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import SectionHeader from '@/components/common/SectionHeader.vue'
import { useAuthGuard } from '@/composables/useAuthGuard'

const props = defineProps({
  center: { type: Object, required: true },
  tab: { type: String, required: true },
})

/** 保存成功后将后端返回的最新用户对象抛给父组件，用于同步工具栏与摘要展示 */
const emit = defineEmits(['saved'])

/** 资料对象：真实模式由 `/users/me` 组装，mock 模式沿用 fixture，缺省时给空对象 */
const profile = computed(() => props.center?.profile || {})

const DEGREE_OPTIONS = [
  { value: 'ASSOCIATE', label: '专科' },
  { value: 'BACHELOR', label: '本科' },
  { value: 'MASTER', label: '硕士' },
  { value: 'DOCTOR', label: '博士' },
]

const { requireAuth } = useAuthGuard()

const form = reactive({
  nickname: '',
  realName: '',
  major: '',
  degree: '',
  graduationYear: '',
  city: '',
  targetJobTitles: '',
})

/** 保存时的对比快照：决定哪些字段需要进入 PATCH 载荷 */
let snapshot = { ...form }

const saving = ref(false)
const errorMessage = ref('')
const cityError = ref('')
/** 城市名单：加载成功后启用自动补全与提交前预校验 */
const cityNames = ref([])
const citySet = ref(new Set())
const cityReady = ref(false)

onMounted(async () => {
  try {
    const { cities } = await getCities()
    cityNames.value = cities
    citySet.value = new Set(cities)
    cityReady.value = true
  } catch {
    // 参考数据不可用时跳过前端预校验，保存仍由服务端 10011 兜底
  }
})

/** el-autocomplete 候选：只返回名单内名称 */
function queryCities(query, callback) {
  callback(filterCities(cityNames.value, query).map((name) => ({ value: name })))
}

/** 城市字段是否被用户改动：存量历史值（白名单外的自由文本）不应阻断其它字段保存 */
function isCityDirty() {
  return form.city.trim() !== (snapshot.city ?? '').trim()
}

/**
 * 校验城市并归一化（如「杭州市」→「杭州」）。
 * 名单未加载或用户没改过城市时放行，避免因参考数据/历史值阻塞保存。
 */
function checkCity() {
  const text = form.city.trim()
  if (!text) {
    cityError.value = ''
    return true
  }
  if (!cityReady.value || !isCityDirty()) {
    cityError.value = ''
    return true
  }
  const resolved = resolveCityName(text, citySet.value)
  if (!resolved) {
    cityError.value = '请输入有效的中国城市名称（如：上海、杭州）'
    return false
  }
  form.city = resolved
  cityError.value = ''
  return true
}

watch(
  () => props.center?.profile,
  (profile) => {
    if (!profile) return
    form.nickname = profile.nickname ?? profile.name ?? ''
    form.realName = profile.realName ?? ''
    form.major = profile.major ?? ''
    form.degree = profile.degree ?? ''
    form.graduationYear = profile.graduationYear ? String(profile.graduationYear) : ''
    form.city = profile.city ?? ''
    form.targetJobTitles = profile.targetJobTitles ?? profile.targetRole ?? ''
    snapshot = { ...form }
    errorMessage.value = ''
  },
  { immediate: true },
)

/** 提交前的本地校验：与后端字段限制保持一致，避免把明显错误发到接口 */
function validate() {
  const nickname = form.nickname.trim()
  if (nickname.length < 2 || nickname.length > 20) {
    return '昵称需为 2–20 个字符'
  }

  const year = form.graduationYear.trim()
  if (year) {
    const value = Number(year)
    if (!Number.isInteger(value) || value < 2000 || value > 2035) {
      return '毕业年份需在 2000–2035 之间'
    }
  }

  const titles = parseJobTitles(form.targetJobTitles)
  if (titles.some((item) => item.length > 32)) {
    return '目标岗位名称过长（单个不超过 32 个字符）'
  }

  if (!checkCity()) return cityError.value

  return ''
}

/** 错误码 → 可读文案；不直接展示原始接口报错 */
function describeSaveError(error) {
  if (error?.code === 10001) return '字段格式不正确，请检查昵称、毕业年份和目标岗位'
  if (error?.code === 10011) return error.message || '请输入有效的中国城市名称'
  if (error?.code === 30003) return '资料不完整，请补充必填项后重试'
  if (error?.code === 20010) return '操作过于频繁，账号已临时锁定，请稍后再试'
  return error?.message || '保存失败，请稍后重试'
}

async function submit() {
  if (saving.value) return
  errorMessage.value = ''

  const invalid = validate()
  if (invalid) {
    errorMessage.value = invalid
    return
  }

  const patch = buildProfilePatch(snapshot, form)
  if (!Object.keys(patch).length) {
    ElMessage.info('资料没有变化')
    return
  }

  saving.value = true
  try {
    const updated = await updateMyProfile(patch)
    snapshot = { ...form }
    ElMessage.success('资料已保存')
    emit('saved', updated)
  } catch (error) {
    // 失败时不清空表单：错误只落在提示行，用户输入原样保留
    errorMessage.value = describeSaveError(error)
  } finally {
    saving.value = false
  }
}

function handleSave() {
  requireAuth(submit)
}
</script>

<style scoped>
.panel {
  padding: var(--space-4);
}

.panel__form-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
}

/* 城市自动补全：占满表单项，候选宽度与输入框一致 */
.panel__city {
  width: 100%;
}

/* 只读学校：展示值与说明小字，视觉上不具备输入框暗示 */
.panel__readonly {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-height: 32px;
  justify-content: center;
}

.panel__readonly-value {
  font-size: 14px;
  line-height: 22px;
  color: var(--color-label);
}

.panel__readonly-hint {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.panel__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
}

.panel__hint {
  margin-right: auto;
  font-size: 12px;
  color: var(--color-label-tertiary);
}

/* 保存失败提示：保留输入，只追加一行可读原因 */
.panel__error {
  margin: 0 0 var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.panel__empty {
  margin-top: var(--space-2);
}

.panel__notices {
  display: flex;
  flex-direction: column;
  margin: var(--space-2) 0 0;
  padding: 0;
  list-style: none;
}

.panel__notice {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
  padding: var(--space-3) 0;
}

.panel__notice + .panel__notice {
  margin-top: var(--space-2);
}

.panel__notice-dot {
  width: 6px;
  height: 6px;
  margin-top: 6px;
  flex-shrink: 0;
  border-radius: 50%;
  background-color: transparent;
}

.panel__notice.is-unread .panel__notice-dot {
  background-color: var(--color-accent);
}

.panel__notice-main {
  min-width: 0;
}

.panel__notice-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-label);
}

.panel__notice.is-unread .panel__notice-title {
  color: var(--color-accent);
}

.panel__notice-type {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 400;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
}

.panel__notice-content {
  margin-top: 2px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.panel__notice-time {
  flex-shrink: 0;
  font-size: 11px;
  color: var(--color-label-tertiary);
}

@media (max-width: 991px) {
  .panel__form-row {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 767px) {
  .panel__notice-time {
    display: none;
  }
}
</style>
