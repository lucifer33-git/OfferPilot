# 宇宙背景三件套（cosmic-backgrounds）

三个零依赖、纯 Canvas 2D 的空间背景库，放在一起便于对比和选型：星云/极光主题星空、超空间星迹、噪声极光点阵。适合启动页/入口页、工作台夜间模式、活动页 Hero 背景。

三者都**不含 DOM 结构**，只创建一块 canvas；页面布局、卡片、文案全部由业务代码决定。文末附一套「点击开启旅程 → 时空穿梭」的转场思路，可直接复用。

---

## 目录内容

| 文件 | 用途 |
| --- | --- |
| `index.html` | 三合一演示页，底部切换三个库，可实时调参 |
| `lib/my-constellation-bg.js` | CosmicCanvas 2.1.3 的 dist 构建，全局 `CosmicCanvas` |
| `lib/starfield.js` | AnnikaV9/starfield.js 1.5.0，UMD，全局 `Starfield` |
| `lib/borealis.min.js` | @diabolic/borealis 1.0.5，UMD，全局 `Borealis` |
| `README.md` | 本文档 |

预览：在目录内起一个静态服务（`python -m http.server 8765`），访问 `index.html`；`index.html` 支持 `?view=starfield`、`?view=borealis`、`#starfield` 直接定位标签。

---

## 选型

| 场景 | 选择 | 理由 |
| --- | --- | --- |
| 启动页 / 入口页 / 安静的氛围底 | Starfield.js 手动模式 | 速度、拖尾、颜色都能压到很弱，无交互负担 |
| 管理后台夜间背景 | Starfield.js 自动模式 | 星迹对内容干扰小，悬停可加速做点缀 |
| 活动页 / AI 产品首屏 | CosmicCanvas `theme:'nebula'` | 自带星云、流星、视差，观感最完整 |
| 极光主题页 | @diabolic/borealis | 唯一真正渲染极光的库（CosmicCanvas 的极光未实现，见下） |
| 需要“工程感”的深色底 | CosmicCanvas + Blueprint 式线框 | 星点 + 网格/标注可叠 |

---

## 一、CosmicCanvas（my-constellation-bg）

- 版本：npm `my-constellation-bg@2.1.3`，实际 dist 头部标注 v2.0.0
- 仓库：<https://github.com/anupamraj176/my-constellation-bg>
- 许可：MIT

### 接入

```html
<canvas id="bg"></canvas>
<script src="./lib/my-constellation-bg.js"></script>
<script>
  const bg = new CosmicCanvas(document.getElementById('bg'), { theme: 'nebula' });
</script>
```

canvas 需要显式尺寸（CSS 宽高 100%），构造时按 `getBoundingClientRect()` 定尺寸，只监听 `window.resize`。

### 可用主题（以 dist 源码为准）

| theme | 底色 | 星数基准 | 特效 |
| --- | --- | --- | --- |
| `midnight` | `#000000` | 800 | 仅星点 |
| `nebula` | `#050510` | 600 | 星云云雾 `nebulaOpacity .25` |
| `aurora` | `#000508` | 500 | 极光（**未绘制**，见下） |
| `galaxy` | `#020108` | 1200 | 星云 + 星团 |
| `minimal` | `#0a0a0a` | 300 | 无流星、弱闪烁 |
| `synthwave` | `#0d0221` | 400 | 品红/青星云 |

> npm README 写的 `cosmic / deep-space / warm-galaxy` 在 2.1.3 的 dist 里**不存在**，不要照抄。

### 关键参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `starCount` | 800 | 基准值，实际按画布面积缩放（`面积/1920×1080` 比例） |
| `backgroundColor` | `#000000` | 每帧整屏填充色 |
| `meteorInterval` | 8000 | 流星间隔（ms），`enableMeteors:false` 可关 |
| `enableTwinkle` / `twinkleIntensity` | true / 0.3 | 闪烁 |
| `enableParallax` / `parallaxStrength` | true / 0.02 | 鼠标视差 |
| `enableNebula` / `nebulaOpacity` / `nebulaColors` | false / 0.15 / 紫蓝 | 星云 |
| `enableClusters` / `clusterCount` | false / 3 | 星团 |
| `performanceMode` | `false` | **布尔值**，不是 `'auto'`；开启后像素比降为 1、星数 ×0.6 |

方法：`pause()` / `resume()` / `togglePause()` / `paused` / `triggerMeteor()` / `setOptions({...})` / `destroy()`。

### ⚠️ 已知缺陷（务必知道）

1. **`aurora` 主题不会画出极光**。源码里 `initAurora()` 会生成 `auroraWaves`，但整个库没有任何使用它的绘制函数（`renderAurora` 不存在）。原生 `theme:'aurora'` 只有深海蓝底 + 星点 + 流星。演示页 `index.html` 里有一段约 40 行的补绘（读取实例的 `auroraWaves`）并明确标注，需要极光效果建议直接用 Borealis。
2. **`enableClickEffect` / `enableTouch` 是空配置**：2.0.0 构建没有绑定 click、touch 事件，点击不会生成流星。
3. **`resize()` 会重复 `ctx.scale(dpr)`**：窗口反复缩放后画面会被逐次放大，长时间页面建议自己控制重建。

---

## 二、Starfield.js（AnnikaV9）

- 版本：1.5.0，无 npm 包，直接从仓库取
- 仓库：<https://github.com/AnnikaV9/starfield.js>
- 在线调参：<https://annikav9.github.io/starfield.js>
- 许可：MIT

### 接入（自动模式）

```html
<div class="starfield" id="bg">
  <button class="starfield-origin">Hover me</button>
</div>
<script src="./lib/starfield.js"></script>
<script>
  Starfield.setup({
    container: document.getElementById('bg'),
    numStars: 240,
    baseSpeed: 1.2,
    trailLength: 0.78,
    starColor: 'rgb(198, 214, 240)',
  });
</script>
```

容器必须有确定尺寸。库会自己创建 canvas（`position:absolute; inset:0; z-index:-1`），并把容器改成 `position:relative`。

### 手动模式（入口页 / 整屏氛围用这个）

```js
Starfield.setup({
  container: stage,
  auto: false,          // 不绑定 origin 元素，无 hover 加速
  numStars: 150,
  baseSpeed: 0.8,
  trailLength: 0.55,
  starColor: 'rgb(160, 192, 236)',
  canvasColor: 'rgb(4, 7, 14)',
});
window.addEventListener('resize', () =>
  Starfield.resize(window.innerWidth, window.innerHeight));
```

手动模式**不会**随窗口自动 resize，需要自己调 `Starfield.resize(w, h)`；`originX/Y` 不传则每次按中心计算。

### 参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `numStars` | 250 | 星数，**启动后不可改** |
| `baseSpeed` | 1 | 速度基底，影响加速度 |
| `trailLength` | 0.8 | 拖尾长度（0-1），数值越高残留越多、越亮 |
| `starColor` | `rgb(255,255,255)` | 只支持 `rgb()` 字符串 |
| `canvasColor` | `rgb(0,0,0)` | 每帧擦除用的颜色 |
| `hueJitter` | 0 | 色相随机幅度（度），仅在创建星点时生效 |
| `maxAcceleration` / `accelerationRate` / `decelerationRate` | 10 / 0.2 / 0.2 | 悬停加速相关 |
| `minSpawnRadius` / `maxSpawnRadius` | 80 / 500 | 星点距原点的生成半径 |

运行时改亮度：`Starfield.config.baseSpeed = 0.9`、`Starfield.config.starColor = 'rgb(...)'`。
星迹亮度来自速度映射的 alpha（`速度/10`），**没有独立透明度参数**，降亮靠降速度、降拖尾、换更暗的颜色。

### ⚠️ 已知缺陷

1. **容器高度容易变 0**：库会把容器改成 `position:relative`，原来 `inset:0` 的尺寸失效，必须显式 `height`（演示页用 `100vh`），否则 canvas 按 0×0 创建，整块纯黑。
2. **canvas 内联 `z-index:-1`**：容器有背景色时会被盖住，需要 `.starfield canvas { z-index: 0 !important; }`。
3. **`numStars` 不能动态改**；`cleanup()` 不取消 rAF，同一页重复 `setup()` 会留下两个绘制循环（画面变亮、速度翻倍）。需要换数量请刷新页面或使用 iframe。
4. 容器尺寸变化后需要手动 `resize()`（自动模式监听的是 `window.resize`，看的是容器 client 尺寸）。

---

## 三、@diabolic/borealis

- 版本：1.0.5
- 仓库：<https://github.com/bugrakaan/borealis>
- 在线演示：<https://bugrakaan.github.io/borealis/>
- 许可：MIT

### 接入

```js
const borealis = new Borealis({
  container: document.getElementById('stage'), // 容器需有尺寸
  fullscreen: false,        // false = 用容器尺寸；true = 固定铺满视口
  density: 58,
  patternAurora: true,
  auroraColor1: [0, 255, 170],
  auroraColor2: [138, 92, 255],
  effect: { type: 'twinkle', aurora: true, deadzone: 12 },
});
```

canvas 默认透明（每帧 `clearRect`），**页面底色/渐变要自己写在容器或 body 上**。

### 关键参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `density` | 50 | 点阵密度（10-100），越高越密越耗性能 |
| `dotSize` | 5 | 点大小系数 |
| `patternAurora` | false | 底纹用极光渐变色（否则纯白） |
| `auroraColor1` / `auroraColor2` | 绿 / 紫 | RGB 数组，可运行时改 |
| `colorScale` | 0.003 | 颜色变化频率 |
| `minOpacity` / `maxOpacity` | 0 / 1 | 底纹透明度区间 |
| `effect.type` | `'wave'` | `wave` / `twinkle` / `none` |
| `effect.aurora` | false | 特效点是否用极光色 |
| `effect.deadzone` | 20 | 中心空洞（0-100） |
| `effect.twinkleSpeed` / `size` / `density` | 50 / 50 / 50 | twinkle 形态参数 |
| `effect.width` / `chance` / `intensity` | 120 / 0.08 / 1 | wave 形态参数 |
| `fullscreen` / `zIndex` | true / 0 | 定位方式与层级 |

方法：`start()` / `stop()` / `resize()` / `redraw()` / `show()` / `hide()` / `toggle()` / `isVisible()` / `isHidden()` / `setOption(k,v)` / `setOptions({...})` / `setEffect(type, opts)` / `destroy()`。

### ⚠️ 已知缺陷

1. **`effect` 必须传对象**。README 示例 `new Borealis({ effect: 'twinkle' })` 是错的：构造里是对象展开，传字符串会被默认值覆盖，实际仍是 `wave`。正确写法 `effect: { type: 'twinkle' }`。
2. 容器若为 `position: static`，库会改成 `relative`，但**不会**给容器高度，需要自己保证。
3. `fullscreen: true` 时 canvas 是 `position: fixed`，会覆盖整个视口，需要自行控制显隐（`show/hide` 或 `stop`）。

---

## 转场思路：点击「开启旅程」的时空穿梭

不是做一个登录页，而是**入口页上的一个交互彩蛋**：卡片（品牌 + 一句文案 + 「开启旅程」主按钮）静止在一层缓慢星迹上；点击后不立即跳转，先让星迹加速、卡片被"吸进"星门，再进入下一屏。

### 常态设置

- Starfield.js 手动模式，稀疏低饱和：`numStars 120-160`、`baseSpeed 0.6-0.9`、`trailLength 0.5-0.6`、`starColor 'rgb(160,192,236)'`
- 卡片玻璃材质：`rgba(9,15,27,.72)` + `backdrop-filter: blur(18px)`，圆角 18px
- 卡片背后一层弱径向光斑，星迹只从卡片背后缓慢扩散

### 时间线（总时长 1.4-1.8s，超过 2s 会拖沓）

| 时间 | 画面 | 实现 |
| --- | --- | --- |
| 0-180ms | 按钮按下，卡片整体轻微内缩 | CSS `:active` / `transform: scale(.985)` |
| 180-1100ms | 星迹加速成飞梭；卡片内容淡出上移，边框发光增强 | `Starfield.setAccelerate(true)`；内容 `opacity:0` + `translateY(-8px)` |
| 900-1500ms | 冷白/浅蓝径向闪光从中心扩散，卡片缩到 `.94` 并淡出 | 全屏 overlay 的 `opacity` + `scale`，`radial-gradient` |
| 1500ms+ | 路由跳转 / 切到下一屏，背景恢复常速 | `Starfield.setAccelerate(false)`，移除状态类 |

### 代码骨架

```js
const stage = document.getElementById('bg');
let warping = false;

document.getElementById('start').addEventListener('click', async () => {
  if (warping) return;                 // 防重复点击
  warping = true;

  document.body.classList.add('is-warping');
  Starfield.setAccelerate(true);       // 唯一必须调的库 API

  await new Promise((r) => setTimeout(r, 1200));

  // location.href = '/next';
  // 或 router.push('/next')

  Starfield.setAccelerate(false);      // 单页应用返回时也要复位
  document.body.classList.remove('is-warping');
  warping = false;
});
```

```css
.card { transition: transform .5s cubic-bezier(.4, 0, .2, 1); }
.card__content { transition: opacity .35s, transform .35s; }

.is-warping .card {
  transform: scale(.94);
  border-color: rgba(150, 200, 255, .5);
  box-shadow: 0 0 60px rgba(110, 168, 255, .35);
}
.is-warping .card__content {
  opacity: 0;
  transform: translateY(-8px);
}

/* 全屏闪光层：z-index 高于卡片、pointer-events: none */
.flash {
  position: fixed;
  inset: 0;
  pointer-events: none;
  opacity: 0;
  background: radial-gradient(circle at 50% 50%,
    rgba(200, 225, 255, .9),
    rgba(110, 168, 255, .35) 35%,
    transparent 70%);
  transition: opacity .35s, transform .6s;
}
.is-warping .flash { opacity: 1; transform: scale(1.4); }
```

### 细节与坑

- **加速强度**看 `maxAcceleration`（默认 10）。想要更强的跃迁感调到 14-18；但降速需要时间，最好在跳转瞬间直接切屏，不要等它慢慢恢复。
- `numStars` 运行时不可改，别想着"加速时加星星"；要更密只能初始化时设好。
- 先缩小再淡出才像"被吸入"，只做淡出会像普通页面切换。
- `prefers-reduced-motion: reduce` 时跳过加速和闪光，只保留 250ms 淡出后跳转。
- 如果背景用 Borealis，可在同一时刻 `borealis.hide()` 做极光收束；用 CosmicCanvas 则先 `pause()`，避免和自绘闪光抢视觉。
- 触发期间要锁住页面滚动和按钮焦点，否则键盘回车会重复触发。

### 可选增强

- **速度线**：`.flash` 叠一层 `repeating-conic-gradient(from 0deg at 50% 50%, transparent 0 4deg, rgba(180,215,255,.12) 4deg 5deg)`，只随 `.is-warping` 出现，比单纯星迹更有穿梭感。
- **卡片方向**：向内缩 + `rotateZ(-1deg)` 比正对缩放自然，幅度控制在 1-2°。
- **音效**：可选，注意默认静音并提供开关，不做也不影响体验。

---

## 通用注意事项

- **层叠**：背景 canvas 一律放 `z-index: 0`，内容层 `z-index: 1+`；`pointer-events: none` 避免挡住表单。
- **DPR**：CosmicCanvas 内部封顶 2；Starfield.js 不处理 DPR（高分屏会略糊）；Borealis 直接用 CSS 像素。
- **一个页面只跑一套动画**：三个库都是独立 rAF 循环，叠用会翻倍耗电；Starfield.js 还是单例，同页不能初始化两次。
- **后台标签页**：Borealis 有 `stop()`，CosmicCanvas 有 `pause()`；Starfield.js 没有暂停 API，只能靠 `visibilitychange` 时手动 `Starfield.cleanup()`（不推荐）或接受空转。
- **移动端**：星迹/点阵在小屏收益低、耗电高，建议 `matchMedia('(max-width: 767px)')` 直接不初始化。

---

## 来源与许可

三个库均为 MIT，第三方代码原样内置在 `lib/`，未做修改；`index.html` 为本仓库自写演示，转场方案为文档化的设计思路，未附带实现页面。

| 库 | 版本 | 仓库 | 更新方式 |
| --- | --- | --- | --- |
| my-constellation-bg / CosmicCanvas | 2.1.3（dist v2.0.0） | <https://github.com/anupamraj176/my-constellation-bg> | `curl -L https://unpkg.com/my-constellation-bg/dist/index.js -o lib/my-constellation-bg.js` |
| starfield.js | 1.5.0 | <https://github.com/AnnikaV9/starfield.js> | `curl -L https://raw.githubusercontent.com/AnnikaV9/starfield.js/master/starfield.js -o lib/starfield.js` |
| @diabolic/borealis | 1.0.5 | <https://github.com/bugrakaan/borealis> | `curl -L https://unpkg.com/@diabolic/borealis/dist/borealis.min.js -o lib/borealis.min.js` |

更新后请重新打开 `index.html` 验证：CosmicCanvas 的极光是否已实现、Borealis 的 `effect` 是否仍要求对象、Starfield.js 是否修复了容器 `position` 覆盖问题。
