<template>
  <div class="uc">
    <div v-if="loading" class="surface-card uc__state">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="error" class="surface-card uc__state">
      <el-result icon="warning" title="个人中心加载失败" :sub-title="error">
        <template #extra>
          <el-button type="primary" @click="load">重试</el-button>
        </template>
      </el-result>
    </div>

    <div v-else-if="!center?.profile" class="surface-card uc__state">
      <EmptyState
        title="暂无个人资料"
        description="当前为空态场景；稍后重试查看资料、通知、好友与会话样本。"
        :icon="UserRound"
      />
    </div>

    <template v-else>
      <!-- 顶部资料摘要卡 -->
      <section class="surface-card uc__profile">
        <span class="uc__avatar" :class="{ 'is-signed-in': currentUser }">
          <template v-if="currentUser">
            {{ currentUser.avatarText || (currentUser.nickname || '演').slice(0, 1) }}
          </template>
          <template v-else>{{ center.profile.avatarText }}</template>
        </span>
        <div class="uc__identity">
          <p class="text-title-3 uc__name">
            {{ currentUser ? currentUser.nickname : center.profile.name }}
          </p>
          <p class="uc__meta">
            {{
              currentUser
                ? `${currentUser.phone || currentUser.student_id || '账号已登录'} · 已登录`
                : `${center.profile.school} · ${center.profile.major}`
            }}
          </p>
        </div>
        <el-button @click="handleEditProfile">编辑资料</el-button>
      </section>

      <!-- 上财专属免费额度：真实模式由 /users/me 的剩余额度组装，缺失时显示「未知」 -->
      <QuotaCard :quota="center.quota" @checked-in="handleQuotaCheckedIn" />

      <!-- 统计指标 -->
      <dl class="uc__stats">
        <div v-for="stat in center.stats" :key="stat.key" class="surface-card uc__stat">
          <dt class="uc__stat-label">{{ stat.label }}</dt>
          <dd class="uc__stat-value">{{ stat.value }}</dd>
        </div>
      </dl>

      <!-- 分段控件：资料 / 通知 / 好友 / 会话 -->
      <el-segmented v-model="activeTab" :options="TABS" />

      <!-- 资料 / 通知 -->
      <UserCenterProfilePanel
        v-if="activeTab === '资料' || activeTab === '通知'"
        :center="center"
        :tab="activeTab"
        @saved="handleProfileSaved"
      />

      <!-- 简历资料：教育 / 项目 / 技能（画像子资源） -->
      <ResumeAssetsPanel v-else-if="activeTab === '简历资料'" />

      <!-- 好友 / 会话 / AI 设置 -->
      <UserCenterSocialPanel
        v-else-if="activeTab === '好友'"
        :center="center"
        @search-friend="handleSearchFriend"
      />
      <MessagesPanel v-else-if="activeTab === '会话'" />
      <AISettingsPanel v-else />
    </template>
  </div>
</template>

<script setup>
/**
 * 个人中心内容区
 * -------------------------------------------------
 * 资料摘要 + 统计 + 四个 Tab（资料/通知/好友/会话）。
 * 数据来自 /api/user-center；覆盖 loading / error / empty / normal。
 * Tab 切换同步 query（便于深链），但不做真实好友关系或权限实现。
 */
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { UserRound } from 'lucide-vue-next'

import EmptyState from '@/components/common/EmptyState.vue'
import { getUserCenter } from '@/api/resources'
import { currentUser, updateCurrentUser } from '@/composables/useAuth'
import { useAsyncData } from '@/composables/useAsyncData'
import { useAuthGuard } from '@/composables/useAuthGuard'
import UserCenterProfilePanel from './UserCenterProfilePanel.vue'
import UserCenterSocialPanel from './UserCenterSocialPanel.vue'
import MessagesPanel from './MessagesPanel.vue'
import AISettingsPanel from './AISettingsPanel.vue'
import QuotaCard from './QuotaCard.vue'
import ResumeAssetsPanel from './profile/ResumeAssetsPanel.vue'

const TABS = ['资料', '简历资料', '通知', '好友', '会话', 'AI 设置']

const route = useRoute()
const router = useRouter()
const initialTab = typeof route.query.tab === 'string' ? route.query.tab : ''
const activeTab = ref(TABS.includes(initialTab) ? initialTab : '资料')

watch(activeTab, (tab) => {
  router.replace({ query: { ...route.query, tab } })
})

const { data: center, loading, error, load } = useAsyncData(getUserCenter, null)
const { requireAuth } = useAuthGuard()

/** 编辑资料：定位到「资料」Tab（资料面板本身就是可编辑表单） */
function handleEditProfile() {
  requireAuth(() => {
    activeTab.value = '资料'
  })
}

function handleSearchFriend() {
  requireAuth(() => ElMessage.info('好友搜索暂未开放'))
}

/**
 * 资料保存成功：后端已返回最新用户对象。
 * 同步顶栏昵称与页面摘要，避免保存后仍显示旧昵称（需重新登录才更新）。
 */
function handleProfileSaved(user) {
  if (!user) return
  updateCurrentUser({ nickname: user.nickname })
  const profile = center.value?.profile
  if (!profile) return
  profile.name = user.nickname || profile.name
  profile.nickname = user.nickname || ''
  profile.avatarText = (user.nickname || '同').slice(0, 1)
  profile.school = user.school || ''
  profile.major = user.major || ''
}

/** 签到成功：用接口返回的剩余额度即时更新卡片数字，并标记今日已签到 */
function handleQuotaCheckedIn(result) {
  if (!center.value?.quota) return
  if (result?.quotaRemaining != null) {
    center.value.quota.remaining = result.quotaRemaining
  }
  // 接口已确认今天签到成功（含同日重放），后续重新拉取个人中心也会拿到 true
  center.value.quota.checkedInToday = true
}

load()
</script>

<style scoped>
.uc {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.uc__state {
  padding: var(--space-4);
}

.uc__profile {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-4);
}

.uc__avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  font-size: 20px;
  font-weight: 600;
  color: var(--color-label-secondary);
  background-color: var(--color-fill);
}

.uc__avatar.is-signed-in {
  color: #ffffff;
  background-color: var(--color-accent);
}

.uc__identity {
  flex: 1;
  min-width: 0;
}

.uc__name {
  color: var(--color-label);
}

.uc__meta {
  margin-top: 2px;
  font-size: 13px;
  color: var(--color-label-tertiary);
}

.uc__stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-3);
  margin: 0;
}

.uc__stat {
  padding: var(--space-3);
}

.uc__stat-label {
  font-size: 12px;
  color: var(--color-label-tertiary);
}

.uc__stat-value {
  margin: 2px 0 0;
  font-size: 24px;
  font-weight: 600;
  color: var(--color-label);
}

@media (max-width: 991px) {
  .uc__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767px) {
  .uc__profile {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
