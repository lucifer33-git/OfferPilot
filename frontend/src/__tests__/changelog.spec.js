/**
 * 更新日志弹窗回归
 * -------------------------------------------------
 * 覆盖：
 * 1. 已读版本保存在 localStorage，只在 latest_version 变化时弹窗；
 * 2. 展示的最新版本来自接口，条目标签按类型归一化；
 * 3. 接口失败静默忽略，不阻塞页面。
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const { fetchChangelog } = vi.hoisted(() => ({ fetchChangelog: vi.fn() }))

vi.mock('@/api/changelog', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, fetchChangelog: (...args) => fetchChangelog(...args) }
})

import {
  CHANGELOG_READ_KEY,
  formatReleaseDate,
  markChangelogVersionRead,
  normalizeChangelog,
  shouldShowChangelog,
} from '@/api/changelog'
import ChangelogDialog from '@/components/common/ChangelogDialog.vue'

const PAYLOAD = {
  latest_version: '1.4.0',
  items: [
    {
      version: '1.4.0',
      title: '账号安全与更新日志',
      released_at: '2026-11-11T09:30:00+08:00',
      entries: [
        { type: 'feature', text: '个人中心支持修改密码' },
        { type: 'fix', text: '修复签到状态刷新后丢失的问题' },
        { type: 'improvement', text: '优化夜间模式下的弹层对比度' },
        { type: 'unknown_type', text: '未知类型保留原标签' },
      ],
    },
    {
      version: '1.3.0',
      title: '旧版本',
      released_at: '2026-10-01T09:30:00+08:00',
      entries: [{ type: 'feature', text: '旧版本条目' }],
    },
  ],
}

beforeEach(() => {
  localStorage.clear()
  fetchChangelog.mockReset()
})

describe('更新日志归一化', () => {
  it('优先匹配 latest_version 对应的版本', () => {
    const data = normalizeChangelog(PAYLOAD)
    expect(data.latestVersion).toBe('1.4.0')
    expect(data.latest?.title).toBe('账号安全与更新日志')
    expect(data.latest?.entries.map((entry) => entry.typeLabel)).toEqual([
      '新功能',
      '修复',
      '优化',
      'unknown_type',
    ])
  })

  it('缺少版本号时不弹窗', () => {
    expect(shouldShowChangelog('')).toBe(false)
    expect(shouldShowChangelog(undefined)).toBe(false)
  })

  it('版本变化才需要弹窗，确认后记住已读版本', () => {
    expect(shouldShowChangelog('1.4.0')).toBe(true)
    markChangelogVersionRead('1.4.0')
    expect(localStorage.getItem(CHANGELOG_READ_KEY)).toBe('1.4.0')
    expect(shouldShowChangelog('1.4.0')).toBe(false)
    expect(shouldShowChangelog('1.5.0')).toBe(true)
  })

  it('非法日期原样展示，不编造日期', () => {
    expect(formatReleaseDate('not-a-date')).toBe('not-a-date')
    expect(formatReleaseDate('')).toBe('')
  })
})

describe('更新日志弹窗', () => {
  async function mountDialog() {
    const wrapper = mount(ChangelogDialog, {
      global: { stubs: { ElDialog: true } },
    })
    await flushPromises()
    return wrapper
  }

  it('版本未读时展示接口返回的最新版本', async () => {
    fetchChangelog.mockResolvedValue(normalizeChangelog(PAYLOAD))
    const wrapper = await mountDialog()

    expect(wrapper.vm.visible).toBe(true)
    expect(wrapper.vm.release?.version).toBe('1.4.0')

    wrapper.unmount()
  })

  it('已读版本不再弹窗', async () => {
    markChangelogVersionRead('1.4.0')
    fetchChangelog.mockResolvedValue(normalizeChangelog(PAYLOAD))
    const wrapper = await mountDialog()

    expect(wrapper.vm.visible).toBe(false)

    wrapper.unmount()
  })

  it('跨多个版本升级时只展示最新一次', async () => {
    // 用户上次只读到 1.2.0，中间隔了 1.3.0，本次仍只展示 1.4.0
    markChangelogVersionRead('1.2.0')
    fetchChangelog.mockResolvedValue(normalizeChangelog(PAYLOAD))
    const wrapper = await mountDialog()

    expect(wrapper.vm.visible).toBe(true)
    expect(wrapper.vm.release?.version).toBe('1.4.0')

    wrapper.unmount()
  })

  it('接口失败静默忽略，不弹窗也不报错', async () => {
    fetchChangelog.mockRejectedValue(new Error('network down'))
    const wrapper = await mountDialog()

    expect(wrapper.vm.visible).toBe(false)

    wrapper.unmount()
  })

  it('点击「知道了」关闭并写入已读版本', async () => {
    fetchChangelog.mockResolvedValue(normalizeChangelog(PAYLOAD))
    const wrapper = await mountDialog()

    wrapper.vm.handleAcknowledge()
    wrapper.vm.handleClosed()
    expect(wrapper.vm.visible).toBe(false)
    expect(localStorage.getItem(CHANGELOG_READ_KEY)).toBe('1.4.0')

    wrapper.unmount()
  })
})
