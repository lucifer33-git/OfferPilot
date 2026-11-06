<template>
  <el-dialog
    v-model="promptVisible"
    width="420px"
    align-center
    append-to-body
    :show-close="false"
    class="login-prompt"
  >
    <div class="login-prompt__body">
      <span class="login-prompt__icon">
        <LockKeyhole :size="22" />
      </span>
      <h2 class="text-title-3 login-prompt__title">该操作需要登录</h2>
      <p class="login-prompt__description">
        访客可以浏览全部页面；提交、保存、生成报告、发帖、上传等操作需要登录后继续。
      </p>
    </div>

    <template #footer>
      <div class="login-prompt__actions">
        <el-button text @click="dismiss">暂不登录</el-button>
        <el-button type="primary" @click="goLogin">去登录</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * 登录提示弹层
 * -------------------------------------------------
 * 挂载在 AppShell 上，所有业务页面共用同一个实例与状态；
 * 关闭/去登录由 useLoginPrompt 统一处理，页面无需关心弹层细节。
 */
import { LockKeyhole } from 'lucide-vue-next'

import { useLoginPrompt } from '@/composables/useAuthGuard'

const { promptVisible, goLogin, dismiss } = useLoginPrompt()
</script>

<style scoped>
.login-prompt__body {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: var(--space-2) 0 var(--space-3);
}

.login-prompt__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  margin-bottom: var(--space-3);
  border-radius: 50%;
  color: var(--color-accent);
  background-color: color-mix(in srgb, var(--color-accent) 10%, transparent);
}

.login-prompt__title {
  color: var(--color-label);
}

.login-prompt__description {
  margin-top: var(--space-2);
  max-width: 320px;
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.login-prompt__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
}
</style>
