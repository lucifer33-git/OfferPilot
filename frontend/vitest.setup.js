/**
 * Node 26 内置的实验性 Web Storage 在未传 `--localstorage-file` 时不可用，
 * 会遮蔽 jsdom 提供的 localStorage / sessionStorage，导致测试读取时报 undefined。
 * 这里优先复用 jsdom 实现，拿不到时退化为内存实现，保证测试可独立运行。
 */
function memoryStorage() {
  const store = new Map()
  return {
    get length() {
      return store.size
    },
    key(index) {
      return [...store.keys()][index] ?? null
    },
    getItem(key) {
      return store.has(String(key)) ? store.get(String(key)) : null
    },
    setItem(key, value) {
      store.set(String(key), String(value))
    },
    removeItem(key) {
      store.delete(String(key))
    },
    clear() {
      store.clear()
    },
  }
}

const scope = typeof window !== 'undefined' ? window : null

for (const key of ['localStorage', 'sessionStorage']) {
  const native = scope?.[key]
  Object.defineProperty(globalThis, key, {
    value: native || memoryStorage(),
    configurable: true,
    writable: true,
  })
}
