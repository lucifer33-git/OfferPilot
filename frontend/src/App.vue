<template>
  <el-config-provider :locale="zhCn">
    <router-view />
    <!-- 更新日志：公开接口，访客同样可见；无新版本或接口失败时静默不弹 -->
    <ChangelogDialog />
  </el-config-provider>
</template>

<script setup>
/**
 * 全局语言包：Element Plus 默认英文，
 * 不配置时输入框字数限制会显示 characters、分页/日期组件同样出现英文。
 * 这里统一成简体中文，保证全站文案一致。
 */
import zhCn from 'element-plus/es/locale/lang/zh-cn'

import ChangelogDialog from '@/components/common/ChangelogDialog.vue'
</script>
