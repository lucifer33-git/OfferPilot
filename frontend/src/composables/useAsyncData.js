/**
 * 异步数据加载（页面通用）
 * -------------------------------------------------
 * 统一维护 loading / error / data，避免每个页面重复 try/catch。
 * 页面在需要分页或筛选时手动调用 load(...)，首屏由调用方在 onMounted 触发。
 */
import { ref } from 'vue'

export function useAsyncData(fetcher, initialValue = null) {
  const data = ref(initialValue)
  const loading = ref(false)
  const error = ref('')

  async function load(...args) {
    loading.value = true
    error.value = ''
    try {
      data.value = await fetcher(...args)
    } catch (err) {
      error.value = err?.message || '加载失败，请稍后重试'
      data.value = initialValue
    } finally {
      loading.value = false
    }
  }

  return { data, loading, error, load }
}
