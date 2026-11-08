import { afterAll, beforeAll, describe, expect, it } from 'vitest'

import { submitJoinApplication } from '@/api/joinUs'
import { normalizeRegistrationStatus } from '@/api/registrationStatus'
import { installMockFetch } from '@/mocks/index'

let uninstall = () => {}

beforeAll(() => {
  uninstall = installMockFetch()
})

afterAll(() => uninstall())

const APPLICATION = {
  name: '张三',
  identity: '2025111191',
  roles: ['前端'],
  skills: '做过 Vue 3 课程项目，负责页面与接口联调',
  weeklyHours: '5–10 小时',
  contact: 'zhangsan@example.com',
}

function registerRequest(body) {
  return fetch('/api/v1/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).then((response) => response.json())
}

describe('加入我们：申请提交（mock 适配层）', () => {
  it('完整字段返回回执编号', async () => {
    const receipt = await submitJoinApplication(APPLICATION)
    expect(receipt.id).toMatch(/^join-/)
  })

  it('缺意向角色时给出可读原因', async () => {
    await expect(submitJoinApplication({ ...APPLICATION, roles: [] })).rejects.toThrow(
      '请选择至少一个意向角色',
    )
  })

  it('同一联系方式重复提交返回 11002', async () => {
    await expect(submitJoinApplication(APPLICATION)).rejects.toThrow('已提交过申请')
  })
})

describe('公测注册：邀请码与名额', () => {
  it('报名状态接口返回真实名额字段', async () => {
    const response = await fetch('/api/v1/auth/registration-status')
    const payload = await response.json()
    expect(payload.data.seat_limit).toBe(1300)
    expect(payload.data.registered_users).toBe(480)
    expect(payload.data.seats_remaining).toBe(820)
    expect(payload.data.registration_open).toBe(true)
  })

  it('缺少邀请码返回 10001，而不是账号或密码错误', async () => {
    const payload = await registerRequest({
      method: 'student_id',
      student_id: '2025111191',
      password: 'Beta2026abc',
      agree_terms: true,
    })
    expect(payload.code).toBe(10001)
    expect(payload.message).toContain('邀请码')
  })

  it('名额满时返回独立的 30011', async () => {
    const payload = await registerRequest({
      method: 'student_id',
      student_id: '2026999999',
      password: 'Beta2026abc',
      invite_code: 'BETA2026',
      agree_terms: true,
    })
    expect(payload.code).toBe(30011)
    expect(payload.message).toContain('名额已满')
  })
})

describe('资料完整度（mock 场景）', () => {
  it('incomplete 场景返回 20%，用于验证简历页提示与二次确认', async () => {
    sessionStorage.setItem('offerpilot_mock_scenario', 'incomplete')
    const response = await fetch('/api/v1/users/me')
    const payload = await response.json()
    expect(payload.data.user.profile_completeness).toBe(20)
    sessionStorage.removeItem('offerpilot_mock_scenario')
  })
})

describe('报名状态归一化', () => {
  const base = {
    registration_open: true,
    seat_limit: 1000,
    registered_users: 812,
    seats_remaining: 188,
    invite_code_required: true,
  }

  it('正常情况保留真实剩余名额与已报名人数', () => {
    expect(normalizeRegistrationStatus(base)).toEqual({
      registrationOpen: true,
      inviteCodeRequired: true,
      seatLimit: 1000,
      registeredUsers: 812,
      seatsRemaining: 188,
      unlimited: false,
      schools: [],
      defaultSchoolCode: '',
    })
  })

  it('seat_limit = 0 视为不限量，seats_remaining 为 null', () => {
    const status = normalizeRegistrationStatus({ ...base, seat_limit: 0, seats_remaining: null })
    expect(status.unlimited).toBe(true)
    expect(status.seatsRemaining).toBeNull()
  })

  it('registration_open = false 标记为暂未开放', () => {
    expect(normalizeRegistrationStatus({ ...base, registration_open: false }).registrationOpen).toBe(
      false,
    )
  })

  it('seats_remaining = 0 保留满额状态', () => {
    expect(normalizeRegistrationStatus({ ...base, seats_remaining: 0 }).seatsRemaining).toBe(0)
  })

  it('seats_remaining 为 null 时按上限与已报名人数推算，不误判满额', () => {
    const status = normalizeRegistrationStatus({ ...base, seats_remaining: null })
    expect(status.seatsRemaining).toBe(188)
  })

  it('关键字段缺失返回 null，页面回落占位说明', () => {
    expect(normalizeRegistrationStatus({ registered_users: 812 })).toBeNull()
    expect(normalizeRegistrationStatus(null)).toBeNull()
  })
})
