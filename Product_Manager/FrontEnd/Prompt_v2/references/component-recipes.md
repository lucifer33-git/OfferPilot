# 组件与状态配方（references/component-recipes.md）

> 从旧版 `ButtonDesign.md`、`LoadingDesign.md`、`BaseCss.txt` 提炼「什么时候用、怎么用、什么时候不要用」。
> 完整参数和更多动效原文仍在旧版目录，本文件只保留项目里高频、可复用的部分。

## 1. 先补 token，再写组件

不要在组件里散落颜色和间距。项目没有 token 时，先建一层：

```css
/* 统一设计令牌：颜色、间距、圆角、阴影、动效 */
:root {
  /* 间距：8pt 体系，4px 只做微调 */
  --fe-space-1: 4px;
  --fe-space-2: 8px;
  --fe-space-3: 16px;
  --fe-space-4: 24px;
  --fe-space-5: 32px;
  --fe-space-6: 48px;
  --fe-space-7: 64px;

  /* 圆角：按项目气质选一套，不要混用 */
  --fe-radius-sm: 6px;
  --fe-radius-md: 10px;
  --fe-radius-lg: 16px;
  --fe-radius-pill: 999px;

  /* 颜色：中性打底，一个强调色 */
  --fe-color-bg: #f5f7fa;
  --fe-color-surface: #ffffff;
  --fe-color-text: #1f2329;
  --fe-color-text-muted: #646a73;
  --fe-color-border: rgb(31 35 41 / 0.1);
  --fe-color-accent: #2563eb;
  --fe-color-danger: #d92d20;
  --fe-color-success: #12b76a;
  --fe-color-warning: #f79009;

  /* 阴影：轻，透明度个位数到 0.12 */
  --fe-shadow-1: 0 1px 2px rgb(0 0 0 / 0.04), 0 4px 12px rgb(0 0 0 / 0.06);
  --fe-shadow-2: 0 2px 8px rgb(0 0 0 / 0.08), 0 12px 32px rgb(0 0 0 / 0.08);

  /* 动效：颜色/透明度快，位移稍慢 */
  --fe-motion-fast: 150ms;
  --fe-motion-base: 250ms;
  --fe-motion-slow: 400ms;
  --fe-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
}
```

**检查**：如果项目已有 Element Plus 变量（`--el-color-primary` 等），优先映射到它，不要另起一套互相打架。

---

## 2. 按钮：先分清「工具页」和「营销页」

旧版 `ButtonDesign.md` 里的弹性、磁吸、涟漪，适合品牌页和趣味产品；后台工具页用多了会显得轻浮，也违反 `gates.md` 的 M3（UI 状态回弹）。

### 2.1 工具页默认：克制的按压

```vue
<template>
  <button class="fe-btn fe-btn--primary" :disabled="loading">
    <span v-if="loading" class="fe-btn__spinner" aria-hidden="true" />
    <slot />
  </button>
</template>

<script setup>
// 工具页按钮：只做轻微按压和透明度变化，不做弹簧
defineProps({
  loading: { type: Boolean, default: false },
})
</script>

<style scoped>
.fe-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--fe-space-2);
  height: 36px; /* 应用内控件高度 32-40px */
  padding: 0 var(--fe-space-3);
  border: 1px solid var(--fe-color-border);
  border-radius: var(--fe-radius-sm);
  background: var(--fe-color-surface);
  color: var(--fe-color-text);
  font: inherit;
  cursor: pointer;
  transition:
    background-color var(--fe-motion-fast) var(--fe-ease),
    opacity var(--fe-motion-fast) var(--fe-ease),
    transform var(--fe-motion-fast) var(--fe-ease);
}

.fe-btn--primary {
  border-color: transparent;
  background: var(--fe-color-accent);
  color: #fff;
}

.fe-btn:hover:not(:disabled) {
  opacity: 0.92;
}

.fe-btn:active:not(:disabled) {
  transform: scale(0.98);
}

.fe-btn:focus-visible {
  outline: 2px solid var(--fe-color-accent);
  outline-offset: 2px;
}

.fe-btn:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

/* 加载图标：只转，不闪 */
.fe-btn__spinner {
  width: 14px;
  height: 14px;
  border: 2px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: fe-spin 700ms linear infinite;
}

@keyframes fe-spin {
  to {
    transform: rotate(360deg);
  }
}

/* 尊重系统「减少动效」 */
@media (prefers-reduced-motion: reduce) {
  .fe-btn,
  .fe-btn__spinner {
    animation: none;
    transition: none;
  }
}
</style>
```

### 2.2 营销页可选：按压回弹

只有明确是品牌页/活动页时才用，并且写豁免记录。

```css
/* 按下缩到 0.94，松手回到 1；用 transition 近似，不引入弹簧库 */
.fe-btn--spring {
  transition:
    transform 180ms cubic-bezier(0.34, 1.56, 0.64, 1),
    box-shadow 180ms var(--fe-ease);
}
.fe-btn--spring:active {
  transform: scale(0.94);
  box-shadow: none;
}
```

### 2.3 其他可选效果

| 效果 | 适用 | 不适用 | 实现要点 |
| --- | --- | --- | --- |
| 波纹跟手 | 营销页主按钮 | 后台高频操作 | 以点击坐标为圆心扩散；用伪元素 + `transform: scale()` |
| 弹性开关 | 设置项、趣味产品 | 表单密集页 | 滑块横向拉伸到 1.35 倍再收回；底色 280ms 过渡 |
| 磁吸按钮 | 桌面端品牌页 | 移动端、表单页 | 指针 120px 内按 0.35 强度偏移；必须做 reduced-motion 兜底 |
| 点赞爆发 | 社区/内容产品 | 工具页 | 缩放 1.3 再回弹；散开小圆点；数字先加后回滚 |

**禁止**：按钮看起来能点却没有事件（K1）；一个页面出现两种以上主按钮样式（K10）。

---

## 3. 加载：先延迟，再骨架，最后才转圈

### 3.1 延迟加载

```js
// 操作超过 300ms 才显示 loading；显示后至少停留 500ms，避免一闪而过
let timer = null
let shownAt = 0

export function beginLoading(setLoading) {
  timer = setTimeout(() => {
    shownAt = Date.now()
    setLoading(true)
  }, 300)
}

export function endLoading(setLoading) {
  clearTimeout(timer)
  const elapsed = Date.now() - shownAt
  const wait = shownAt ? Math.max(0, 500 - elapsed) : 0
  setTimeout(() => setLoading(false), wait)
}
```

### 3.2 骨架屏

```vue
<template>
  <div v-if="loading" class="fe-skeleton" aria-busy="true" aria-label="正在加载">
    <div class="fe-skeleton__row" v-for="i in 3" :key="i">
      <div class="fe-skeleton__avatar" />
      <div class="fe-skeleton__lines">
        <div class="fe-skeleton__line" />
        <div class="fe-skeleton__line fe-skeleton__line--short" />
      </div>
    </div>
  </div>
  <slot v-else />
</template>

<script setup>
// 骨架屏：用占位块还原真实布局，加载完成后 300ms 淡入替换
defineProps({
  loading: { type: Boolean, default: false },
})
</script>

<style scoped>
.fe-skeleton__row {
  display: flex;
  gap: var(--fe-space-3);
  padding: var(--fe-space-3);
}

.fe-skeleton__avatar {
  width: 40px;
  height: 40px;
  border-radius: var(--fe-radius-md);
  background: #eef0f3;
}

.fe-skeleton__line {
  height: 12px;
  margin-bottom: var(--fe-space-2);
  border-radius: var(--fe-radius-sm);
  background: linear-gradient(90deg, #eef0f3 25%, #f7f8fa 37%, #eef0f3 63%);
  background-size: 400% 100%;
  animation: fe-shimmer 1200ms ease infinite;
}

.fe-skeleton__line--short {
  width: 60%;
}

@keyframes fe-shimmer {
  0% {
    background-position: 100% 0;
  }
  100% {
    background-position: 0 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .fe-skeleton__line {
    animation: none;
  }
}
</style>
```

### 3.3 进度条

- 先快后慢（幂次 3 缓动），1300ms 到 100%；
- 不要停在 99% 假装；
- 完成时变成功色，百分比轻微弹一下即可，不要放庆祝动画。

### 3.4 Element Plus 映射

| 场景 | 优先用 | 说明 |
| --- | --- | --- |
| 按钮加载 | `<el-button :loading="loading">` | 不要自己再叠一层 spinner |
| 列表骨架 | `<el-skeleton :rows="3" animated />` | 关闭 animated 时更克制 |
| 空状态 | `<el-empty description="暂无任务">` | 在 `#description` 里写下一步建议 |
| 错误结果 | `<el-result status="error" title="加载失败">` | 加「重试」按钮 |
| 区块加载 | `v-loading="loading"` | 只在超过 300ms 时打开 |

---

## 4. 四种必备状态

每个数据区块都要回答这四个问题：

| 状态 | 用户看到什么 | 必须包含 | 禁止 |
| --- | --- | --- | --- |
| loading | 骨架屏或轻量 spinner | 加载范围明确，不遮住无关区域 | 整页白屏、闪一下 |
| empty | 图标 + 一句说明 + 下一步行动 | 告诉用户「为什么空」和「怎么开始」 | 只写「暂无数据」 |
| error | 说明 + 重试 + 不影响其他区块 | 保留用户已输入内容 | 只 `console.error` |
| disabled | 降透明度 + `not-allowed` + 原生 disabled | 说明为什么不可用（tooltip 或旁边文字） | 仅靠颜色变浅 |

### 4.1 空状态示例

```vue
<template>
  <div class="fe-empty">
    <div class="fe-empty__icon" aria-hidden="true">□</div>
    <h3 class="fe-empty__title">还没有任务</h3>
    <p class="fe-empty__desc">新建第一个任务后，它会出现在这里。</p>
    <el-button type="primary" @click="$emit('create')">新建任务</el-button>
  </div>
</template>

<script setup>
// 空状态：说明「为什么空」+「下一步做什么」
defineEmits(['create'])
</script>

<style scoped>
.fe-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--fe-space-3);
  padding: var(--fe-space-7) var(--fe-space-4);
  text-align: center;
}
.fe-empty__icon {
  font-size: 32px;
  color: var(--fe-color-text-muted);
}
.fe-empty__title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}
.fe-empty__desc {
  margin: 0;
  color: var(--fe-color-text-muted);
  font-size: 14px;
}
</style>
```

---

## 5. 表格页的最小完整形态

一个数据表格页至少包含：

1. 标题 + 一句话说明；
2. 筛选/搜索区（可折叠）；
3. 主操作按钮（唯一主按钮）；
4. 表格：loading、empty、error、分页、总数；
5. 行操作：编辑/删除，删除需二次确认；
6. 移动端：横向滚动或卡片化，320px 不溢出。

**不要**：为了「看起来满」而编造 20 行假数据；用显式占位符或空态。

---

## 6. 动效选择速查

| 需求 | 用时 | 曲线 | 只动 |
| --- | --- | --- | --- |
| 颜色/透明度变化 | 150-250ms | `cubic-bezier(0.2, 0.8, 0.2, 1)` | `color` / `background-color` / `opacity` |
| 位移/缩放 | 250-400ms | 同上 | `transform` |
| 展开/收起 | 200-300ms | 同上 | `grid-template-rows` 或 `transform`（避免 height） |
| 页面进入 | 300-500ms | 缓出 | `opacity` + `translateY(8px)` |
| 骨架流光 | 1200ms 循环 | linear | `background-position` |

**统一兜底**：

```css
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

---

## 7. 旧版文件索引

| 需要什么 | 去哪里 |
| --- | --- |
| 完整按钮动效参数 | `FrontEnd/BaseDesign_Prompt/ButtonDesign.md` |
| 完整加载动效参数 | `FrontEnd/BaseDesign_Prompt/LoadingDesign.md` |
| 全局基础样式 | `FrontEnd/BaseCss/BaseCss.txt` |
| Apple 风格令牌与示例 | `FrontEnd/BaseCss/AppledesignCss.md` |
| Element Plus 安装与组件 | `FrontEnd/HTML_Reference/ElementPlus.md` |
| 背景素材 | `FrontEnd/Material Library/`（先看各自 README 的许可） |
