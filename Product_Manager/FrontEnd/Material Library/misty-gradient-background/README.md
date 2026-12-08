# 雾感渐变背景（misty-gradient-background）

浅绿渐变 + 三层径向光晕 + 三团缓慢漂移的模糊色块 + 手写等高线 + 纸张颗粒。纯 CSS、无 JavaScript 动画、无第三方依赖；可选叠加一张实景照片。

适合作为**全屏应用背景**、页面氛围底或大面积留白区的底层。  
不太适合**信息密集型页面**：大面积模糊色块会与表格、图表抢注意力；也不建议同一页面挂多份背景层，`blur(72px)` 的填充成本会叠加。

---

## 目录内容

| 文件 | 用途 |
| --- | --- |
| `index.html` | 单文件演示页，双击用 Chrome / Edge 打开即可预览，右下角可切换照片叠层与减弱动效 |
| `MistyGradientBackground.vue` | Vue 3 `<script setup>` 组件，固定铺满视口，可作为应用背景层 |
| `assets/field-mist.jpg` | 晨雾草地实景，2560×1440，约 441 KB |
| `assets/leaf-mist.jpg` | 叶片特写实景，2560×1440，约 423 KB |
| `README.md` | 本文档 |

文件构成与素材库其他条目一致：`README.md` + `index.html` + 一个组件实现 + `assets/`，没有额外的 CSS / JS 依赖。

---

## 快速预览

直接打开 `index.html`。页面只展示背景本身与一个内容层示例：

- 默认只显示渐变、光晕、等高线和颗粒；
- 右下角可切换「草地薄雾 / 叶片特写」照片叠层；
- 可勾选「减弱动效」，模拟 `prefers-reduced-motion` 下的静态效果。

---

## 接入步骤

### 一、Vue 3 项目

1. 把整个 `misty-gradient-background/` 复制到宿主项目，例如 `src/visual/misty-gradient-background/`。
2. 在全局布局中挂载一次，并把内容层抬到背景之上：

```vue
<script setup>
import MistyGradientBackground from './visual/misty-gradient-background/MistyGradientBackground.vue'
import fieldMist from './visual/misty-gradient-background/assets/field-mist.jpg'

// 不需要照片时传空字符串即可
const photo = fieldMist
</script>

<template>
  <div class="layout">
    <MistyGradientBackground :photo="photo" :photo-opacity="0.24" />
    <header class="topbar">...</header>
    <main class="page">...</main>
  </div>
</template>

<style scoped>
.layout { position: relative; }
.topbar, .page { position: relative; z-index: 1; }
</style>
```

3. 组件默认 `position: fixed`，每个应用只挂一次；如果只想铺满某个容器，给 `.mist-bg` 覆盖 `position: absolute`，并让父容器满足 `position: relative; overflow: hidden`。

### 二、纯 HTML / CSS 项目

1. 从 `index.html` 复制 `.mist-bg` 的 HTML 结构与对应 CSS，放到 `<body>` 最外层。
2. 照片叠层是可选空图层：设置 `background-image` 与 `opacity` 即可；不需要时删掉该节点。
3. 保持层级约定：背景 `z-index: 0`，页面内容 `z-index: 1+`，背景层 `pointer-events: none`。
4. 宿主已有固定顶栏、弹窗或地图时，只提高内容层，不要提高背景层。

---

## 组件参数

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `photo` | `string` | `''` | 可选实景叠层图片 URL；留空时只显示渐变。Vue 中传 `import` 后的地址 |
| `photoOpacity` | `number` | `0.24` | 照片叠层透明度，建议 0.12–0.35；过高会盖住渐变与颗粒 |

---

## 参数与令牌

核心颜色、模糊与动效都写死在组件 scoped 样式和演示页中，便于整包剪走；需要跟宿主主题一致时再替换。

| 用途 | 内置值 | 位置 | 说明 |
| --- | --- | --- | --- |
| 页面底色（上 / 中 / 下） | `#eef5ee` / `#f5f8f1` / `#eaf0e6` | `.mist-bg` | 浅绿纸张底 |
| 左上光晕 | `rgb(186 226 203 / 0.78)` | `.mist-bg__wash` | 薄荷 |
| 右上光晕 | `rgb(248 232 198 / 0.62)` | `.mist-bg__wash` | 晨光 |
| 底部光晕 | `rgb(150 199 168 / 0.42)` | `.mist-bg__wash` | 深绿 |
| 色块模糊 | `blur(72px)` | `.mist-bg__blob` | 三团，只动 `transform` |
| 漂移周期 | `28s ease-in-out infinite alternate` | `.mist-bg__blob` | 三个色块错开延迟 |
| 等高线 | `rgb(27 94 56 / 0.12)` | `.mist-bg__lines` | 5 条手写 SVG path |
| 颗粒 | `opacity: 0.16` | `.mist-bg__grain` | 内联 `feTurbulence` 噪声 |
| 照片叠层 | `opacity: 0.24` | `photoOpacity` | 透明度由参数控制 |

---

## 性能与降级

1. **无 JavaScript 动画**：组件不创建 rAF、不监听事件，动画完全交给 CSS，页面隐藏时浏览器会自动节流。
2. **只动 `transform`**：色块用 `translate3d + scale`，不触发重排；`will-change: transform` 已限制在三个色块上。
3. **`prefers-reduced-motion: reduce`**：自动关闭色块漂移；演示页还提供手动「减弱动效」开关。
4. **固定层只挂一次**：`position: fixed` 的背景层放在应用最外层；每个页面重复挂载会叠加绘制成本。
5. **`blur(72px)` 是主要成本**：色块面积按 `vw` 计算，大屏 + 高 DPR 下填充率较高；低端设备可减小色块尺寸或去掉 `blur`。
6. **移动端**：背景本身可用，但建议只保留渐变与颗粒、关闭色块漂移，或把三团色块换成静态径向渐变，减少 GPU 占用。
7. **图片体积**：两张 JPG 合计约 864 KB。生产环境建议转成 WebP / AVIF，并生成移动端较小尺寸；不选照片时不会发起图片请求。

---

## 自定义

- **换图**：保持 `assets/field-mist.jpg`、`assets/leaf-mist.jpg` 文件名覆盖即可；建议使用 16:9、无文字、低对比的实景图。
- **换色**：修改 `.mist-bg`、`.mist-bg__wash`、`.mist-bg__blob--*` 的颜色。
- **换层级**：背景固定 `z-index: 0`，内容层按需提高；不建议提高背景层，否则会盖住页面。
- **换前缀**：类名均以 `mist-bg` 开头；宿主有同名类时整体替换为项目前缀。
- **调照片**：通过 `photoOpacity` 控制强度；不需要照片时留空 `photo`，渐变仍然完整。

---

## 已知限制

- 只有浅色主题；深色模式需要另做一套底色与光晕，不能直接反色。
- `position: fixed` 的背景层遇到祖先元素带 `transform` / `filter` 时会改为相对该祖先定位，必须挂在根布局或 `<body>` 下。
- 照片是固定裁切，没有艺术方向（art direction）；窄屏会裁掉两侧，必要时用 `<picture>` 换图。
- `mask-image` 在极旧浏览器不生效时会显示完整等高线，不会破版，但渐隐效果消失。
- 照片叠层是整屏铺满，透明度调高后会同时削弱渐变、光晕和颗粒的层次。
- 视觉包不包含字体；宿主需自备字体，演示页使用系统字体栈。

---

## 素材来源与授权

| 素材 | 说明 |
| --- | --- |
| `assets/field-mist.jpg` | 2026-11-26 使用 AI 图片生成能力生成的晨雾草地氛围图，非图库下载 |
| `assets/leaf-mist.jpg` | 同日生成的叶片特写氛围图，非图库下载 |

AI 生成内容无图库授权费与署名要求；商用前按所用平台的生成内容条款及发布方规范确认，必要时替换为实拍或已授权图库图。代码与文档为项目内视觉资产，可随本项目复用；未引入任何第三方库或图库素材。

---

## 浏览器兼容

- 使用 `linear-gradient`、`radial-gradient`、`filter: blur()`、`mask-image`（含 `-webkit-` 前缀），Chrome / Edge / Safari 现代版本均可用。
- 不支持 `mask-image` 的旧浏览器会显示完整等高线，不影响布局。
- 演示页的毛玻璃效果使用 `backdrop-filter`，不属于背景组件本体；不支持时只影响演示页观感。
