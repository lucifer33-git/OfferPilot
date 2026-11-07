<template>
  <el-tooltip content="本次未调用模型，内容为固定模板" placement="top" effect="light">
    <span class="template-badge">模板生成</span>
  </el-tooltip>
</template>

<style scoped>
.template-badge {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  padding: 1px 8px;
  border-radius: var(--radius-pill);
  font-size: 11px;
  font-weight: 500;
  line-height: 17px;
  color: var(--color-label-secondary);
  background-color: var(--color-fill-secondary);
  cursor: default;
}
</style>
