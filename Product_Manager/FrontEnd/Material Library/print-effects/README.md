# 印刷与手作质感（print-effects）

三种"非数字原生"的视觉质感，都基于 Canvas / SVG、无框架依赖：

1. **riso-screen**：孔版印刷的双色网点，暖橘 + 冷蓝两块墨版，不含文字，适合当背景或底图
2. **pixlated**：原生 Web Components，给图片和背景加胶片颗粒 / 噪点
3. **Rough.js**：手绘抖动矢量，适合流程图、架构草图、教学示意

`27_kirby`（漫威四色胶印）与 `vintageJS`（旧照片滤镜）已在筛选时移除，本素材不包含；Kirby 的工艺说明保留在 `BaseDesign_Prompt/KirbyRoughStyle.md`，需要时可单独取用。

---

## 目录内容

| 文件 | 用途 |
| --- | --- |
| `index.html` | 三合一演示页，底部切换，可实时调参 |
| `lib/riso-screen.js` | 孔版网点引擎，单文件无依赖，依赖宿主提供若干全局量 |
| `lib/pixlated.js` | `<pixlated-image>` 自定义元素 |
| `lib/pixlated-bg.js` | `<pixlated-bg>` 自定义元素 |
| `lib/utils.js` | pixlated 的噪声工具，被上面两个模块 `import './utils.js'`，**必须同目录** |
| `lib/rough.js` | Rough.js 4.6.6 UMD 构建，全局 `rough` |
| `README.md` | 本文档 |

预览：目录内起静态服务（`python -m http.server 8767`），打开 `index.html`；支持 `?view=riso|pixlated|rough` 或 `#riso` 直接定位。

---

## 选型

| 场景 | 选择 | 理由 |
| --- | --- | --- |
| 海报/首屏底图、双色品牌视觉 | riso-screen | 网点角度 + 套印偏移，印刷感最正 |
| 图片/卡片需要"胶片感" | pixlated | 一个标签搞定，还能逐帧抖动 |
| 流程图、架构图、白板示意 | Rough.js | 手绘但不失结构，文字仍清晰 |
| 需要印刷质感又要可读文字 | riso 底图 + 原生文字 | 本素材的 riso 演示刻意不含文字，文字层交给 HTML |

---

## 一、riso-screen（双色无字版）

- 仓库：<https://github.com/QiuQiuNB666/riso-screen>
- 在线 demo：<https://qiuqiunb666.github.io/riso-screen/>
- 单文件、无构建、无依赖

### 它解决什么

普通做法是一张点阵 tile 反复平铺，三块版共用同一角度，叠出来是棋盘格；浓度只能预生成几档；逐帧动画里网点不动或乱闪。这个模块做了三件事：

- **每块墨一个角度**，两两相差 30°（mod 90），三版叠印读作玫瑰花纹理
- **连续色阶**：`TONE.at(ink, t)` 取 0-1 任意浓度，60 档
- **逐帧 boil**：每 8 个输出帧换一版网点（3Hz），模拟手工印刷的轻微不匀

### 接入：先给宿主底座

模块依赖四个全局量，必须在 `riso-screen.js` **之前**定义：

```html
<script>
  var INK = { warm: '#e8552a', cool: '#3b6f9e', dark: '#26252e' };
  var OFFSET = { warm: [2, 1], cool: [-1, 2], dark: [0, 0] };
  var L = {}; // 每块墨一个离屏 canvas 的 2d context

  function mulberry32(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      var t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
</script>
<script src="./lib/riso-screen.js"></script>
```

然后按输出尺寸建三块离屏层（`dark` 即使不画也要建，`initTones()` 会用到）：

```js
['warm', 'cool', 'dark'].forEach((key) => {
  const c = document.createElement('canvas');
  c.width = 900; c.height = 560;
  L[key] = c.getContext('2d');
});

initTones(); // 只调一次
```

### 双色版画法

本素材只用 warm / cool 两块版，不含任何文字：

```js
// 每帧
setBoil(frame);                 // 必须在画之前调
L.warm.clearRect(0, 0, W, H);
L.cool.clearRect(0, 0, W, H);

// 太阳：同心圆做出连续色阶
[[238, .10], [194, .18], [150, .30], [108, .46], [70, .63], [34, .85]]
  .forEach(([r, t]) => {
    L.warm.fillStyle = TONE.at('warm', t);
    L.warm.beginPath();
    L.warm.arc(cx, cy, r, 0, 7);
    L.warm.fill();
  });

// 山丘
L.cool.fillStyle = TONE.at('cool', .5);
L.cool.beginPath();
L.cool.ellipse(270, 520, 390, 160, 0, 0, 7);
L.cool.fill();

// 合成：纸 → 两块版 multiply
out.fillStyle = '#f4ecd6';
out.fillRect(0, 0, W, H);
out.globalCompositeOperation = 'multiply';
out.drawImage(L.warm.canvas, OFFSET.warm[0], OFFSET.warm[1]);
out.drawImage(L.cool.canvas, OFFSET.cool[0], OFFSET.cool[1]);
out.globalCompositeOperation = 'source-over';
```

`TONE.at(key, t)` 返回的是 CanvasPattern，可以直接当 `fillStyle` 用；`TONE.warm / TONE.cool / TONE.dark` 是预设的 0.7 / 0.6 / 0.3 档。

### 可调常数

| 常数 | 默认 | 说明 |
| --- | --- | --- |
| `CELLW` | 5.25 | 网点格宽（最终 px），低于 4 会被视频编码吃掉 |
| `PAT_K` | 5 | 超采样倍数，低于 4 旋转会糊 |
| `PAT_CELLS` | 8 | tile 为 8×8 格 |
| `TONE_LEVELS` | 60 | 色阶级数 |
| `BOIL_EVERY` | 8 | 每 8 帧换一版 = 3Hz |
| `BOIL` | true | 总开关，false 冻结版本 |
| `MISREG` | 1 | 套印抖动总强度 |
| `INK_MAX` | .92 | 单墨浓度上限，满墨会糊成死黑 |

### 坑

1. **角度只能是 15° / 75° / 45°**。改成 0/30/60 数学等价，但会和像素栅格硬叠出"纱窗"摩尔纹。
2. **套印偏移不要塞进 pattern**，要在合成时整层 `drawImage(layer, OFFSET)`；塞进 pattern 会叠两遍，而且线条不会跟着动。
3. **网点 boil 比线条 boil 慢一个量级**。网点跟着每帧换会闪成噪点爬行。
4. **暗部别让三块墨同时满**。总墨超过 200% 纸就没了，暗部让最深的墨单独扛。
5. `setBoil(f)` 要在每帧绘制前调用；同一版本会 early-return，不会重复重建。
6. 性能：1080×1080 / 626 帧实测渲染耗时 +82%，mp4 体积 ×2.6-2.9，出片时 crf ≤16。

---

## 二、pixlated

- npm：`pixlated@2.1.0`
- 仓库：<https://github.com/Bridgetamana/pixlated>
- 在线 demo：<https://pixlated.vercel.app/>

### 接入

```html
<script type="module" src="./lib/pixlated.js"></script>
<script type="module" src="./lib/pixlated-bg.js"></script>
```

两个文件都会 `import './utils.js'`，三个文件必须放在同一目录。

### 用法

```html
<pixlated-image
  src="photo.jpg"
  intensity="0.3"
  width="520"
  height="324"
  alt="带颗粒的图片"
/>

<pixlated-bg intensity="0.18" color="#0d1322">
  <h1>内容照常排版</h1>
</pixlated-bg>
```

| 属性 | 默认 | 说明 |
| --- | --- | --- |
| `src` | 必填 | 图片地址 |
| `intensity` | 0.1 | 噪点强度 0-1 |
| `width` / `height` | 400 | `pixlated-image` 的 canvas 尺寸 |
| `alt` | 无 | 无障碍描述 |
| `animated` | 无 | 加上即逐帧抖动，模拟胶片颗粒 |
| `color` | `#09090b` | 仅 `pixlated-bg`，底色 |

### 坑

1. **`src` 必须在元素插入 DOM 前设好**。空元素先升级会报 `src attribute is required`，且 canvas 尺寸为 0。推荐 `document.createElement` 后补齐属性再 `appendChild`。
2. **图片跨域会污染 canvas**，组件内部要 `getImageData` 做噪点，要求图片同源或带 CORS 头。演示页用运行时生成的 data URL 规避。
3. `pixlated-bg` 的 canvas 绝对定位铺满宿主，宿主需要自己的宽高。
4. 改 `intensity` / `color` / `animated` 会立即重绘；`width` / `height` 改的是 canvas 像素尺寸，不是 CSS 尺寸。

---

## 三、Rough.js

- 版本：4.6.6
- 官网：<https://roughjs.com>
- 仓库：<https://github.com/rough-stuff/rough>

### 接入

```html
<svg id="board" width="900" height="560" viewBox="0 0 900 560"></svg>
<script src="./lib/rough.js"></script>
<script>
  const svg = document.getElementById('board');
  const rc = rough.svg(svg);
  svg.appendChild(rc.rectangle(70, 110, 210, 118, { fill: '#8fb7ff' }));
</script>
```

Canvas 版把 `rough.svg(el)` 换成 `rough.canvas(canvasEl)`，其余 API 一致。

### API

`rc.rectangle / rc.circle / rc.ellipse / rc.line / rc.linearPath / rc.polygon / rc.arc / rc.curve / rc.path`，每个图形接受同一套样式参数。

| 参数 | 作用 | 常用值 |
| --- | --- | --- |
| `roughness` | 抖动强度 | 0.5-2.5 |
| `bowing` | 线条弯曲 | 0-2 |
| `fillStyle` | `hachure` / `cross-hatch` / `zigzag` / `dots` / `solid` | 按气质选 |
| `hachureAngle` | 排线角度 | -41 / 41 |
| `hachureGap` | 排线间距 | 4-10 |
| `fillWeight` | 排线粗细 | 1-2 |
| `stroke` / `strokeWidth` | 描边 | 与正文同色、1.5-2.5 |
| `seed` | 随机种子 | 固定，保证刷新不变 |

三档参考：

| 档位 | roughness | bowing | hachureGap |
| --- | --- | --- | --- |
| 轻手绘 | 0.8 | 0.5 | 8 |
| 涂鸦 | 1.6 | 1.2 | 6 |
| 草图 | 2.6 | 2.0 | 4 |

### 坑

1. **SVG 只写 `viewBox` 不够**，在 flex 容器里视口高度可能算成 0，图形画了但看不见。必须给 `width` / `height`。
2. 文字不要手绘。用原生 `<text>` 叠在 SVG 上，保证可读性。
3. 固定 `seed`；"换一组手抖"时整体换种子，否则局部图形会乱跳。
4. `hachureGap` 太小 + 路径太复杂会让 SVG 节点数暴涨，注意性能。
5. 按 2x 尺寸设计再缩放，线宽不会被拉糊。

---

## 通用注意

- **层叠**：背景 canvas 放 `z-index: 0`，内容层 `z-index: 1+`；交互元素加 `pointer-events: auto`。riso 的 canvas 是 `<canvas>`，pixlated 是自定义元素，Rough 是 SVG，三者都别覆盖表单。
- **性能**：riso 每帧重绘两张网点 pattern，建议 30fps 上限；pixlated 的 `animated` 也是逐帧 `getImageData`，大面积慎用；Rough 只在参数变化时重绘。
- **移动端**：网点在高 DPI 小屏上会变密，适当调大 `CELLW`；颗粒强度建议 ≤0.2。
- **导出**：riso 截图/录制时把 crf 压到 ≤16，否则网点被编码器抹平。

---

## 来源与许可

| 库 | 版本 | 许可 | 仓库 | 更新 |
| --- | --- | --- | --- | --- |
| riso-screen | 单文件 | 见仓库 | <https://github.com/QiuQiuNB666/riso-screen> | `curl -L https://raw.githubusercontent.com/QiuQiuNB666/riso-screen/main/riso-screen.js -o lib/riso-screen.js` |
| pixlated | 2.1.0 | Apache-2.0 | <https://github.com/Bridgetamana/pixlated> | `curl -L https://unpkg.com/pixlated@2.1.0/src/pixlated.js -o lib/pixlated.js`（bg 与 utils 同理） |
| Rough.js | 4.6.6 | MIT | <https://github.com/rough-stuff/rough> | `curl -L https://unpkg.com/roughjs@4.6.6/bundled/rough.js -o lib/rough.js` |

第三方代码原样内置，未修改；`index.html` 为本仓库自写演示。更新后请回归验证：riso 的网点角度与 boil、pixlated 的 `src` 初始化顺序、Rough 的 SVG 尺寸。
