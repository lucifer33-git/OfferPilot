<template>
  <div class="page page--wide">
    <UserCenterContent />
  </div>
</template>

<script setup>
/**
 * 个人中心（规划文档 §4.6 P-11）
 * -------------------------------------------------
 * 页面只做容器，内容与四态渲染在 UserCenterContent 中。
 */
import UserCenterContent from './components/UserCenterContent.vue'
</script>
