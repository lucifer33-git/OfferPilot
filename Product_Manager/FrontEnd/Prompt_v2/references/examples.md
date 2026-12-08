# 正例与反例（references/examples.md）

> 规则告诉你「不要什么」，例子告诉你「要什么」。只读规则，模型很容易换个方式继续犯错；看正反例，才知道边界。
> 这里的代码是骨架，不是让你原样抄；颜色、间距、文案都要换成本项目的真实值。

## 1. 三组高频正反例

### 1.1 首屏：三等分卡片 vs 有主次的版式

**反例（一眼 AI）**

```text
标题居中
副标题居中
主按钮居中
下面三张等宽卡片：图标 + 标题 + 两行说明
```

问题：S1 三等分卡片、S3 首屏全居中、S4 AI 模板、C5 强调色分散。

**正例**

```text
左栏（约 58%）：
  一个能说明产品做什么的标题（不超过两行）
  一句具体说明（不超过两行）
  一个主按钮 + 一个次要链接
  一行真实证明：客户名 / 数据来源 / 版本号
右栏（约 42%）：
  真实产品截图，或一个可操作的示例
  截图允许出血到右边缘，不缩成一张小卡片
```

要点：最多两个元素居中；主视觉和文字不在一条中轴线上；首屏只留一个主按钮。

### 1.2 颜色：紫蓝渐变 vs 一个主色

**反例**

```css
.hero {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}
.hero h1 {
  background: linear-gradient(90deg, #8b5cf6, #3b82f6);
  -webkit-background-clip: text;
  color: transparent;
}
```

问题：C1 紫蓝渐变 + 渐变字；C7 框架默认色；C5 强调色面积过大。

**正例**

```css
:root {
  --fe-color-bg: #f7f8fa;
  --fe-color-text: #1f2329;
  --fe-color-muted: #646a73;
  --fe-color-accent: #1f6feb; /* 一个主色，和产品有关，不是框架默认蓝 */
}

.hero {
  background: var(--fe-color-bg); /* 实色底 */
}

.hero__title {
  color: var(--fe-color-text); /* 实色字 */
  font-size: clamp(32px, 4vw, 48px);
  line-height: 1.15;
  letter-spacing: -0.01em;
}

.hero__lede {
  color: var(--fe-color-muted); /* 层级靠灰度，不靠第二种强调色 */
  font-size: 17px;
  line-height: 1.6;
  max-width: 36em;
}
```

### 1.3 交互：每张卡都上浮 vs 一个信号

**反例**

```css
.card {
  transition: all 0.3s ease;
}
.card:hover {
  transform: translateY(-6px) scale(1.02);
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.4);
}
.card img {
  transition: transform 0.3s;
}
.card:hover img {
  transform: scale(1.08) rotate(2deg);
}
```

问题：M1 `transition: all`、M4 每张卡同样上浮 + 多效果叠加、C9 浓黑投影。

**正例**

```css
.card {
  border: 1px solid var(--fe-color-border);
  border-radius: var(--fe-radius-md);
  background: var(--fe-color-surface);
  box-shadow: var(--fe-shadow-1);
  transition:
    border-color var(--fe-motion-fast) var(--fe-ease),
    box-shadow var(--fe-motion-fast) var(--fe-ease);
}

/* 只有可点击的卡片才响应；一个信号：边框变深 + 阴影略增 */
.card--clickable:hover {
  border-color: rgb(31 35 41 / 0.2);
  box-shadow: var(--fe-shadow-2);
}

.card--clickable:focus-visible {
  outline: 2px solid var(--fe-color-accent);
  outline-offset: 2px;
}
```

---

## 2. 正例：一个工具页首屏（Vue3 + Element Plus）

```vue
<template>
  <section class="workbench-hero">
    <!-- 左栏：说明 + 主行动；不居中，和右侧视觉错开 -->
    <div class="workbench-hero__copy">
      <p class="workbench-hero__meta">任务审核 · 当前 12 条待处理</p>
      <h1 class="workbench-hero__title">把待审核的任务一次处理完</h1>
      <p class="workbench-hero__lede">
        按风险排序，先看高风险项；批量通过前会再确认一次。
      </p>
      <div class="workbench-hero__actions">
        <el-button type="primary" size="large" @click="$emit('start')">
          开始审核
        </el-button>
        <el-button text @click="$emit('rules')">查看审核规则</el-button>
      </div>
      <p class="workbench-hero__proof">规则版本 v2.3 · 最近更新 2026-11-20</p>
    </div>

    <!-- 右栏：真实产品截图或可操作示例，允许出血 -->
    <figure class="workbench-hero__visual">
      <img :src="previewSrc" alt="任务审核界面预览" />
      <figcaption>真实界面截图，不是用 div 拼的假界面。</figcaption>
    </figure>
  </section>
</template>

<script setup>
// 工具页首屏：一个主行动、一个真实视觉、一个证明信号
defineProps({
  previewSrc: {
    type: String,
    required: true,
  },
})
defineEmits(['start', 'rules'])
</script>

<style scoped>
.workbench-hero {
  display: flex;
  align-items: center;
  gap: clamp(32px, 5vw, 72px);
  max-width: 1280px;
  min-height: min(720px, 88dvh); /* 用 dvh，不用 100vh */
  margin: 0 auto;
  padding: 48px 32px;
}

.workbench-hero__copy {
  flex: 1 1 58%;
  min-width: 0;
}

.workbench-hero__meta {
  margin: 0 0 var(--fe-space-3);
  color: var(--fe-color-text-muted);
  font-size: 14px;
}

.workbench-hero__title {
  margin: 0 0 var(--fe-space-3);
  color: var(--fe-color-text);
  font-size: clamp(32px, 3.4vw, 48px);
  line-height: 1.15;
  letter-spacing: -0.01em;
}

.workbench-hero__lede {
  margin: 0 0 var(--fe-space-4);
  max-width: 34em;
  color: var(--fe-color-text-muted);
  font-size: 17px;
  line-height: 1.6;
}

.workbench-hero__actions {
  display: flex;
  align-items: center;
  gap: var(--fe-space-3);
}

.workbench-hero__proof {
  margin: var(--fe-space-4) 0 0;
  color: var(--fe-color-text-muted);
  font-size: 13px;
}

.workbench-hero__visual {
  flex: 1 1 42%;
  margin: 0;
  min-width: 0;
}

.workbench-hero__visual img {
  width: 100%;
  height: auto;
  border: 1px solid var(--fe-color-border);
  border-radius: var(--fe-radius-lg);
  box-shadow: var(--fe-shadow-2);
}

.workbench-hero__visual figcaption {
  margin-top: var(--fe-space-2);
  color: var(--fe-color-text-muted);
  font-size: 12px;
}

/* 窄屏：改成上下排列，视觉在文字之后 */
@media (max-width: 900px) {
  .workbench-hero {
    flex-direction: column;
    align-items: flex-start;
    min-height: auto;
    padding: 32px 20px;
  }
}
</style>
```

对应规则：S3 打破中轴、S7 首屏装得下、C1 无渐变、C5 一个强调色、M1 不用 `transition: all`、A1 图片有 alt。

---

## 3. 正例：数据区块的四态

```vue
<template>
  <section class="task-panel">
    <header class="task-panel__head">
      <h2>待审核任务</h2>
      <span class="task-panel__count">{{ total }} 条</span>
    </header>

    <!-- loading：骨架屏，不整页白屏 -->
    <el-skeleton v-if="status === 'loading'" :rows="4" animated />

    <!-- error：说明 + 重试，不影响页面其他区块 -->
    <el-result
      v-else-if="status === 'error'"
      status="error"
      title="加载失败"
      sub-title="网络或服务异常，请重试。"
    >
      <template #extra>
        <el-button type="primary" @click="$emit('retry')">重试</el-button>
      </template>
    </el-result>

    <!-- empty：告诉用户为什么空、下一步做什么 -->
    <el-empty v-else-if="status === 'empty'" description="没有待审核任务">
      <el-button @click="$emit('refresh')">刷新</el-button>
    </el-empty>

    <!-- success：真实数据 -->
    <el-table v-else :data="rows" row-key="id">
      <el-table-column prop="title" label="任务" min-width="240" />
      <el-table-column prop="risk" label="风险" width="96" />
      <el-table-column prop="createdAt" label="提交时间" width="180" />
      <el-table-column label="操作" width="140" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="$emit('review', row)">审核</el-button>
        </template>
      </el-table-column>
    </el-table>
  </section>
</template>

<script setup>
// 数据区块必须覆盖 loading / error / empty / success 四态
defineProps({
  status: {
    type: String,
    default: 'loading',
    validator: (v) => ['loading', 'error', 'empty', 'success'].includes(v),
  },
  rows: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
})
defineEmits(['retry', 'refresh', 'review'])
</script>
```

---

## 4. 参考驱动：把「好看」拆成可执行的借用点

来自第三篇文章的核心方法：不要笼统说「参考这个网站」，要说清楚**借什么、不借什么**。

### 4.1 参考卡

| 参考 | 借什么 | 不借什么 |
| --- | --- | --- |
| 图 A | 首屏留白比例、标题与正文的字号差 | 品牌色、Logo、插画 |
| 图 B | 列表的行高、分隔线、信息层级 | 整页布局、文案 |
| 图 C | 主按钮的位置和大小 | 按钮的渐变和阴影 |

### 4.2 提示词

```text
为 {{PAGE}} 设计界面，主要任务是 {{JOB}}。
参考图 A 的留白比例和字号差，参考图 B 的列表层级，参考图 C 的主按钮位置。
使用项目现有的颜色和字体；只保留一个强调色；统一间距与圆角。
不要复制参考网站的品牌标志、文案、插画和整页布局。
如果使用开源组件，列明组件名、来源和许可。
先输出一页 DESIGN.md，再写代码。
```

### 4.3 DESIGN.md 模板（参考 Refero Styles 的思路）

```markdown
# {{PAGE}} 设计说明

## 1. 页面任务
- 使用者：
- 要完成的一件事：
- 唯一主行动：

## 2. 颜色
| 角色 | 值 | 来源 |
| --- | --- | --- |
| 背景 |  | 项目 token / 新定义 |
| 表面 |  |  |
| 正文 |  |  |
| 次要文字 |  |  |
| 强调 |  |  |
| 危险 |  |  |

## 3. 字体
- 标题：
- 正文：
- 数字/代码：
- 中文回退：

## 4. 间距与圆角
- 间距档位：
- 圆角档位：
- 容器最大宽度：

## 5. 组件状态
- 按钮：hover / active / focus / disabled / loading
- 输入：focus / error / disabled
- 数据区块：loading / empty / error / success

## 6. 动效
- 颜色/透明度：
- 位移：
- reduced-motion 兜底：

## 7. 不做什么
- 不用的颜色：
- 不用的组件：
- 不借的参考资产：
```

---

## 5. 反例清单（看到就停）

| 反例 | 对应规则 | 为什么 |
| --- | --- | --- |
| 紫蓝渐变大标题 | C1 | 最容易被认出的 AI 生成风格 |
| 标题上方一行小字「预告」 | X5 | 删掉不丢信息，就是装饰 |
| 三张等宽图标卡 | S1 | 没有主次，像模板 |
| 每个卡片都 hover 上浮 | M4 | 所有元素都在喊，等于没重点 |
| 假头像 + 假名字 + 假评价 | X1/X2 | 不可信，且一眼假 |
| 表单点了提示「已提交」但没接口 | K2 | 欺骗用户 |
| 只有正常态，没有空/错/加载 | K4-K6 | 真实数据一定会空、会错 |
| 直接用 `#409EFF` 当品牌色 | C7 | 框架默认色，没有产品判断 |
| 所有页面都套同一套瑞士网格 | S4/C8 | 规则本身变成新模板 |
| 为了「满」而堆装饰文字 | X7 | 信息密度不等于可信度 |

---

## 6. 怎么判断「够了」

交付前问三个问题：

1. **删掉装饰，页面还成立吗？** 成立，说明结构是对的。
2. **把 Logo 换成竞品，页面还成立吗？** 不成立，说明是为这个产品做的。
3. **用户能在 5 秒内说出下一步点哪里吗？** 能，说明主行动清楚。
