<template>
  <div class="mist-bg" aria-hidden="true">
    <div class="mist-bg__wash" />
    <div class="mist-bg__blob mist-bg__blob--mint" />
    <div class="mist-bg__blob mist-bg__blob--sage" />
    <div class="mist-bg__blob mist-bg__blob--sun" />

    <svg class="mist-bg__lines" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">
      <g fill="none" stroke="currentColor" stroke-width="1">
        <path d="M-120 742C120 664 244 742 430 706S736 580 962 620s330 96 558 34" />
        <path d="M-120 810C140 730 262 806 468 768s330-122 560-84 316 92 540 30" />
        <path d="M-120 878C160 800 300 870 520 834s336-120 566-82 306 88 514 28" />
        <path d="M-120 674C100 600 250 668 420 638s300-118 528-88 344 92 592 22" />
        <path d="M-120 606C120 540 230 598 414 572s312-108 534-80 346 88 592 18" />
      </g>
    </svg>

    <div
      v-if="photo"
      class="mist-bg__photo"
      :style="{ backgroundImage: `url(${photo})`, opacity: photoOpacity }"
    />
    <div class="mist-bg__grain" />
  </div>
</template>

<script setup>
/**
 * 雾感渐变背景（纯 CSS，无第三方依赖）
 * -------------------------------------------------
 * 固定铺满视口，作为应用或页面的氛围底层：
 * - 浅绿渐变 + 三层径向光晕；
 * - 三团缓慢漂移的模糊色块，只改变 transform；
 * - 5 条手写等高线 + 内联噪声颗粒；
 * - 可选实景照片叠层，通过 photo 传入图片 URL。
 *
 * 层级约定：背景固定 z-index: 0，内容层需要抬到 z-index: 1 以上，
 * 并给内容容器设置 position: relative。
 */
defineProps({
  /** 可选实景叠层图片 URL（Vue 中传 import 后的地址）；留空时只显示渐变 */
  photo: { type: String, default: '' },
  /** 实景叠层透明度，0 - 1 */
  photoOpacity: { type: Number, default: 0.24 },
})
</script>

<style scoped>
.mist-bg {
  position: fixed;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background: linear-gradient(180deg, #eef5ee 0%, #f5f8f1 44%, #eaf0e6 100%);
}

/* 顶层光晕：左上薄荷、右上晨光、底部深绿 */
.mist-bg__wash {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(56% 46% at 8% 2%, rgb(186 226 203 / 0.78) 0%, transparent 62%),
    radial-gradient(42% 38% at 96% 0%, rgb(248 232 198 / 0.62) 0%, transparent 66%),
    radial-gradient(60% 50% at 52% 108%, rgb(150 199 168 / 0.42) 0%, transparent 68%);
}

/* 缓慢漂移的有机色块，只动 transform，保证性能 */
.mist-bg__blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(72px);
  will-change: transform;
  animation: mist-drift 28s ease-in-out infinite alternate;
}

.mist-bg__blob--mint {
  top: -14%;
  left: -8%;
  width: 46vw;
  height: 46vw;
  background: radial-gradient(circle at 40% 40%, rgb(157 214 180 / 0.72), transparent 68%);
}

.mist-bg__blob--sage {
  top: 22%;
  right: -14%;
  width: 42vw;
  height: 42vw;
  background: radial-gradient(circle at 50% 50%, rgb(206 222 176 / 0.6), transparent 70%);
  animation-delay: -9s;
}

.mist-bg__blob--sun {
  bottom: -26%;
  left: 24%;
  width: 52vw;
  height: 40vw;
  background: radial-gradient(circle at 50% 50%, rgb(240 218 172 / 0.4), transparent 70%);
  animation-delay: -17s;
}

/* 等高线装饰：只作为极淡的纹理 */
.mist-bg__lines {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  color: rgb(27 94 56 / 0.12);
  mask-image: linear-gradient(180deg, transparent 2%, #000 38%, #000 82%, transparent 100%);
  -webkit-mask-image: linear-gradient(180deg, transparent 2%, #000 38%, #000 82%, transparent 100%);
}

/* 可选实景：整屏铺满，透明度由 props 控制 */
.mist-bg__photo {
  position: absolute;
  inset: 0;
  background-position: center;
  background-size: cover;
  filter: saturate(0.9);
}

/* 纸张颗粒：弱化数字屏的平整感 */
.mist-bg__grain {
  position: absolute;
  inset: 0;
  opacity: 0.16;
  mix-blend-mode: multiply;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.86' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.5'/%3E%3C/svg%3E");
}

@keyframes mist-drift {
  from {
    transform: translate3d(0, 0, 0) scale(1);
  }
  to {
    transform: translate3d(3.5%, 2.5%, 0) scale(1.06);
  }
}

@media (prefers-reduced-motion: reduce) {
  .mist-bg__blob {
    animation: none;
  }
}
</style>
