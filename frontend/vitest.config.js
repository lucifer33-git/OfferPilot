import { fileURLToPath } from 'node:url'
import { mergeConfig, defineConfig, configDefaults } from 'vitest/config'
import viteConfig from './vite.config.js'

// vite.config.js 现在是函数式配置（需要 loadEnv 读取代理目标），这里先求值再合并
const resolvedViteConfig =
  typeof viteConfig === 'function'
    ? viteConfig({ mode: 'test', command: 'serve' })
    : viteConfig

export default mergeConfig(
  resolvedViteConfig,
  defineConfig({
    test: {
      environment: 'jsdom',
      setupFiles: ['./vitest.setup.js'],
      exclude: [...configDefaults.exclude, 'e2e/**'],
      root: fileURLToPath(new URL('./', import.meta.url)),
      // App.vue 通过 unplugin 解析 Element Plus 组件，其 ES 产物会 import .css；
      // 不走 Vite 转换时 Node 会报 Unknown file extension ".css"（App.spec.js 因此失败）。
      server: {
        deps: {
          inline: ['element-plus'],
        },
      },
    },
  }),
)
