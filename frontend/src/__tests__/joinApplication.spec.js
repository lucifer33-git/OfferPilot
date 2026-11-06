import { afterAll, beforeAll, describe, expect, it } from 'vitest'

import { submitJoinApplication } from '@/api/joinUs'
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
  it('公测配置返回 1000 名额上限', async () => {
    const response = await fetch('/api/v1/auth/public-beta')
    const payload = await response.json()
    expect(payload.data.quota.total).toBe(1000)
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
