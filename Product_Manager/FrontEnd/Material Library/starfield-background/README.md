# 星空 / 星座背景（starfield-background）

夜间深蓝底上缓慢漂移的星点：星点之间按距离连成「星座」，鼠标靠近会把星点推开，并与近处星点拉出连线。纯 Canvas 2D 绘制，不依赖任何图片、字体、CDN 或第三方库。

适合放在**全屏背景层**：铺满应用主内容区或整页，做夜间模式的氛围底。  
不太适合放在**卡片背景**：连线在 300–600px 的小容器里会显得拥挤且稀疏（粒子数有下限 24），鼠标排斥也会与卡片内的交互抢注意力；如果一定要用，建议把 `MAX_PARTICLES` / `MIN_PARTICLES` / `AREA_PER_PARTICLE` 一起调小，并且只保留星点、关掉鼠标连线。

---

## 目录内容

| 文件 | 用途 |
| --- | --- |
| `index.html` | 单文件演示页，双击用 Chrome / Edge 打开即可运行，可实时调参 |
| `StarfieldBackground.vue` | OfferPilot 现役组件的原样副本，Vue 3 `<script setup>`，可直接复制进项目 |
| `README.md` | 本文档 |

---

## 接入步骤

### 一、Vue 3 项目

1. 把 `StarfieldBackground.vue` 放进项目，例如 `src/components/shell/StarfieldBackground.vue`。
2. 在**父容器**里作为第一个子节点引入：

```vue
<template>
  <main class="stage">
    <StarfieldBackground :active="isDark" />
    <div class="scroller">
      <RouterView />
    </div>
  </main>
</template>

<script setup>
import { computed } from 'vue'
import StarfieldBackground from '@/components/shell/StarfieldBackground.vue'

// active 为 true 才启动动画，一般跟随夜间模式；传 false 会立即停帧并清空画布
const isDark = computed(() => /* 你的主题判断 */ false)
</script>

<style scoped>
.stage {
  position: relative;   /* 必须：canvas 是 absolute inset:0，需要定位上下文 */
  overflow: hidden;     /* 必须：裁掉溢出，避免星点画到相邻栏 */
  min-height: 100vh;    /* 必须有明确尺寸，组件按父级 clientWidth/Height 计算画布 */
}

.scroller {
  position: relative;   /* 必须：内容抬到 canvas 之上 */
  z-index: 1;           /* canvas 固定 z-index:0 */
  height: 100%;
  overflow-y: auto;
}
</style>
```

**父容器的三个硬条件**

- `position: relative`：canvas 用 `position: absolute; inset: 0` 定位。
- `overflow: hidden`：星点按容器尺寸回弹，但高亮连线有 1px 线宽，不裁剪会在边缘渗出。
- 有确定的宽高：组件读 `parentElement.clientWidth / clientHeight`，父级高度为 0 时不会启动。

**滚动容器要分离**：canvas 必须是滚动容器的**兄弟**，不能放在滚动内容内部。否则页面一滚动，背景就跟着走，而且组件监听的是父容器的 `mousemove`，滚动后坐标会错位。参考 OfferPilot 的结构：`main`（relative + hidden）里放 canvas 与 `div.scroller`（relative + z-index:1 + overflow-y:auto）两个兄弟。

**组件内已自带** `pointer-events: none`，不会挡住点击；`aria-hidden="true"`，对读屏软件透明。

### 二、纯 HTML 项目

直接用 `index.html`：

- 演示页的 canvas 是 `position: fixed; inset: 0` 铺满视口；换到项目里时改成 `position: absolute; inset: 0`，并让父级满足上面的三个条件。
- 需要搬走的代码在文件内联 `<script>` 里，一共四块：
  - `CONFIG`：全部可调参数，改这里；
  - `particleCount()` / `rebuildParticles()`：星点数量与初始化；
  - `resize()`：DPR 与画布尺寸，含 `ctx.setTransform`；
  - `drawFrame()`：漂移、排斥、两级连线；配套 `start()` / `stop()` / `sync()` 与鼠标、`visibilitychange` 监听。
- 页面上的滑块只是 `CONFIG` 的可视化外挂，接入项目时可以整块删掉，保留 `CONFIG` 即可。
- 想让鼠标事件跟着某个容器走（而不是整个窗口），把 `window.addEventListener('mousemove', …)` 换到容器上，并用 `canvas.getBoundingClientRect()` 校正坐标——组件里就是这么做的。

---

## 参数表

Vue 组件里的参数都是文件顶部的常量；演示页里对应参数集中在 `CONFIG` 对象中，下表两列一一对应（`starCount` 与大小范围是演示页额外拆出来的）。

| 参数 | 演示页名 | 默认值 | 含义 | 调大的后果 | 调小的后果 |
| --- | --- | --- | --- | --- | --- |
| —（演示页专有） | `starCount` | 启动时按面积换算出的 24–70 | 星点总数；组件里恒由面积自动计算 | 更密、连线更多，帧率下降 | 更稀，可能整屏几乎没有连线 |
| `MAX_PARTICLES` | `autoMax` | 70 | 星点数量上限 | 星更密、连线更多，帧率下降明显（O(n²)） | 星更稀疏，超过阈值后可能没有连线 |
| `MIN_PARTICLES` | `autoMin` | 24 | 星点数量下限 | 小容器里也保持密度，但卡片里会挤 | 小容器几乎看不到星点 |
| `AREA_PER_PARTICLE` | `areaPerStar` | 24000 | 每多少 px² 一颗星 | 星变稀 | 星变密，很快撞到上限 |
| `LINK_DIST` | `linkDist` | 120 | 星点互相连线的距离阈值（px） | 连线更长更多，接近满屏蛛网 | 只剩零星短线，像独立星点 |
| `MOUSE_LINK_DIST` | `mouseLinkDist` | 170 | 鼠标与星点连线的距离阈值（px） | 光标的「引力」范围更大 | 只有贴脸时才连线 |
| `REPEL_RADIUS` | `repelRadius` | 96 | 鼠标排斥半径（px） | 推开范围大，鼠标周围出现明显空洞 | 排斥变弱；设为 0 等于关闭排斥 |
| `REPEL_STRENGTH` | `repelStrength` | 1.2 | 排斥力度（每帧最大位移 px） | 星点被弹飞，运动变「滑腻」 | 排斥几乎看不见 |
| `MAX_DPR` | `maxDpr` | 2 | devicePixelRatio 上限 | 高分屏更锐利，显存/像素成本按平方增长 | 更省性能，星点边缘发虚 |
| 漂移速度 | `driftSpeed` | 0.25 | 速度基底，实际 `vx/vy = (random-0.5) × 该值`（即 ±0.125 px/帧） | 星点明显流动，容易分散注意力 | 接近静止，像静态星图 |
| `STAR_COLOR` | `starColor` | `rgba(198,220,255,0.72)` | 星点填充色（偏冷白） | 提高 alpha 更亮更抢眼 | 降低 alpha 更含蓄，深色底上可能发灰 |
| `LINK_COLOR` | `linkAlpha` | `0.32`（前缀 `rgba(110,160,230,…)`） | 星点连线颜色，再乘上「距离越近越亮」的系数 | 星座感更强 | 连线若有若无，只剩星点 |
| `MOUSE_LINK_COLOR` | — | `rgba(130,180,255,0.38)` | 鼠标连线颜色，比星点连线略亮一档 | 光标拖尾更明显 | 与星点连线混在一起 |
| 线宽系数（写死） | — | 1.1 / 0.9 | 连线粗细 = 距离系数 × 线宽系数 | 线条更实 | 线条更虚 |
| `STAR_SIZE`（写死） | `starSizeMin` / `starSizeMax` | 0.5 / 1.9 | 星点半径范围（px） | 星更大更像光点 | 更细碎，远看接近噪点 |

星点半径在组件里写死为 `Math.random() * 1.4 + 0.5`（0.5–1.9px），演示页把它拆成了可调范围。

---

## 性能与降级

现役组件里已经内置的约束，复用时**不要逐条删掉**：

1. **粒子数封顶 70**：按容器面积计算（`面积 / 24000`），再夹在 24–70 之间。大屏不会无限增长。
2. **DPR 封顶 2**：4K + 200% 缩放时若用真实 DPR（可能是 3–4），画布像素数是 CSS 像素的 9–16 倍，填充率直接压垮集显。
3. **标签页隐藏即停帧**：`visibilitychange` 触发 `sync()`，不可见时 `cancelAnimationFrame` 并清空画布，不在后台空转。
4. **`prefers-reduced-motion: reduce` 不启动**：系统开启「减少动态效果」时 `shouldRender()` 返回 false；样式里还有一条 `display: none` 双保险。
5. **窄屏（`max-width: 767px`）不启动**：移动端不值得为氛围背景耗电，且小屏上星点被连线糊成一团。两个媒体查询都监听了 `change`，插拔显示器或改系统设置时会自动切换。
6. **`active` 外部开关**：只有夜间模式才传 `true`，白天不创建 rAF。
7. **尺寸与卸载清理**：`ResizeObserver` + 150ms 防抖重建；卸载时清 rAF、清定时器、断开 observer、移除所有监听。

**为什么不建议移动端和低端机开**：每帧要做 `O(n²)` 的距离计算（70 颗 ≈ 2400 次 `hypot`）加大量独立 `stroke()` 调用，在低端 Android 上会稳定吃掉 3–8ms 主线程；小屏上粒子密度视觉收益也低。

---

## 已知限制

- **连线是 O(n²)**。70 颗尚可，150 颗时每帧约 1.1 万次距离计算，且每条线都是一次独立路径绘制，没有批量合并。想加粒子必须先换空间网格 / 四叉树，否则不要放开 `MAX_PARTICLES`。
- **高 DPR 大屏像素成本高**。DPR 封顶 2 后，4K 全屏仍是约 3320 万像素的清除与重绘；容器越大越贵。
- **多实例会叠加开销**。同时挂三个卡片背景就是三份 rAF + 三套粒子，没有共享时钟。需要多处使用时，优先只保留一处全屏背景。
- **每次 resize 会重建粒子**，窗口拖动过程中星点位置会重新随机（有 150ms 防抖，松手后才重建）。
- **鼠标只认鼠标事件**，触屏没有对应的「排斥 + 连线」，移动端本来也不启动。
- **坐标依赖父容器**：把 canvas 放进滚动内容里、或父级 `transform` 导致 `getBoundingClientRect` 与 `clientWidth` 不一致时，鼠标位置会偏。
- **没有离屏画布、没有 WebGL**，纯 2D 逐帧重绘，属于「够用就好」的实现。

---

## 来源与许可

- 原始出处：`dataclawhub-union-dev/frontend/src/components/ParticleBackground.vue`（中数联物流科技 dataclawhub 主站的星座背景）。
- 现役版本：`OfferPilot/frontend/src/components/shell/StarfieldBackground.vue`，在 AppShell 主内容区作为夜间模式背景层使用。
- 两者均为**自有代码**，没有使用第三方图片、字体或动画库。可自由复用、修改、商用，无需署名；若方便，保留本段出处说明即可。

### 与原始实现的差异（移植时做了什么）

| 项 | dataclawhub 原始版 | OfferPilot 现役版 |
| --- | --- | --- |
| 装饰元素 | 行星、恒星十字光芒、星云、流星、像素飞机与尾迹 | 全部移除，只保留星点与连线 |
| 鼠标效果 | 鼠标轨迹光点 + 点击涟漪 + 排斥 | 排斥 + **鼠标—星点连线**（新增），无轨迹与涟漪 |
| 定位方式 | `position: fixed` 铺满窗口，按 `window.innerWidth/Height` 取尺寸 | `position: absolute; inset: 0` 铺满父容器，按 `clientWidth/Height` 取尺寸 |
| 事件绑定 | 挂在 `window` 上，坐标即视口坐标 | 挂在父容器上，坐标用 `getBoundingClientRect()` 校正，滚动/嵌套布局不偏 |
| 粒子数量 | 30–120，密度 `1/16000` | 24–70，密度 `1/24000` |
| 配色 | 暖橙（默认）/ 绿色（终端风格），跟随主题 | 冷白星点 + 冷蓝连线，固定为夜间配色 |
| 颜色管理 | 每帧读 Pinia 主题 store | 编译期常量，不依赖任何 store |
| DPR | 不封顶 | 封顶 2 |
| 尺寸响应 | `window.resize` 去抖 | `ResizeObserver` 监听父容器（容器变化也能重建） |
| 暂停策略 | 仅在挂载时检查一次 reduced-motion | 标签页隐藏 / reduced-motion / 窄屏 / `active=false` 全部实时响应，可恢复 |
| 外部开关 | 无，挂载即跑 | `active` prop，夜间模式才启用 |
| 卸载清理 | 移除 window 监听 | 额外清理 rAF、防抖定时器、ResizeObserver、三个媒体/文档监听 |
| 边界行为 | 绿色模式上下循环，其它模式回弹 | 统一回弹 |
| 类型 | `<script setup lang="ts">` | `<script setup>`（无 TS，零类型依赖） |
