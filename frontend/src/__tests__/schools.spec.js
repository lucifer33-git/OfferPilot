/**
 * 三校学号规则 + 邀请码前缀识别 + 名额归一化
 */
import { describe, expect, it } from 'vitest'

import { normalizeRegistrationStatus, resolveInviteSchool } from '@/api/registrationStatus'
import { normalizeQuota } from '@/api/quota'
import {
  getStudentIdRule,
  identifySchool,
  validateStudentId,
} from '@/constants/schools'
import { describeRegisterError } from '@/constants/register'

describe('学校识别', () => {
  it('按 key / 全名 / 简称识别同一所学校', () => {
    expect(identifySchool('SUFE')).toBe('SUFE')
    expect(identifySchool('上海财经大学')).toBe('SUFE')
    expect(identifySchool('上财')).toBe('SUFE')
    expect(identifySchool('北京邮电大学')).toBe('BUPT')
    expect(identifySchool('武汉理工')).toBe('WHUT')
    expect(identifySchool('未知大学')).toBe('')
  })

  it('学校由邀请码决定，不能靠学号反推（上财/北邮规则相同）', () => {
    expect(getStudentIdRule('SUFE').pattern).toBe(getStudentIdRule('BUPT').pattern)
    expect(getStudentIdRule('WHUT').pattern).not.toBe(getStudentIdRule('SUFE').pattern)
  })
})

describe('学号即时校验', () => {
  it('上财 / 北邮：4 位年份 + 6 位编号', () => {
    expect(validateStudentId('SUFE', '2025111191').state).toBe('valid')
    expect(validateStudentId('BUPT', '2025111191').state).toBe('valid')
    expect(validateStudentId('SUFE', '1999111191').state).toBe('invalid')
    expect(validateStudentId('SUFE', '202511119').state).toBe('incomplete')
  })

  it('武汉理工：10 + 两位年份 + 6 位编号', () => {
    expect(validateStudentId('WHUT', '1024123456').state).toBe('valid')
    expect(validateStudentId('WHUT', '2024123456').state).toBe('invalid')
    expect(validateStudentId('WHUT', '102412345').state).toBe('incomplete')
  })

  it('只接受数字；学校未识别时只校验位数，不误报格式', () => {
    expect(validateStudentId('SUFE', '20251111a1').state).toBe('digits')
    expect(validateStudentId('', '1024123456').state).toBe('valid')
    expect(validateStudentId('', '2024123456').state).toBe('valid')
    expect(validateStudentId('', '102412345').state).toBe('incomplete')
  })
})

describe('邀请码前缀识别与本校名额', () => {
  const status = normalizeRegistrationStatus({
    registration_open: true,
    seat_limit: 1601,
    registered_users: 0,
    seats_remaining: 1601,
    default_school_code: 'SUFE',
    schools: [
      {
        school_code: 'SUFE',
        school_name: '上海财经大学',
        invite_code_prefix: 'sufe-',
        seat_limit: 1000,
        registered_users: 0,
        seats_remaining: 1000,
      },
      {
        school_code: 'BUPT',
        school_name: '北京邮电大学',
        invite_code_prefix: 'bupt-',
        seat_limit: 500,
        registered_users: 0,
        seats_remaining: 500,
      },
    ],
  })

  it('按 invite_code_prefix 解析学校并取本校剩余名额', () => {
    const school = resolveInviteSchool('bupt-beta-2026', status)
    expect(school).toMatchObject({ key: 'BUPT', name: '北京邮电大学', seatsRemaining: 500 })
    expect(school.seatsRemaining).toBe(500)
    expect(school.viaDefault).toBe(false)
  })

  it('无前缀老码按 default_school_code 回退（offerpilot-beta-2026 → 上财）', () => {
    const school = resolveInviteSchool('offerpilot-beta-2026', status)
    expect(school).toMatchObject({ key: 'SUFE', seatsRemaining: 1000, viaDefault: true })
  })

  it('前缀匹配大小写不敏感', () => {
    expect(resolveInviteSchool('  BUPT-BETA-2026  ', status)?.key).toBe('BUPT')
  })

  it('没有默认学校时无前缀码返回 null，不猜测学校', () => {
    const withoutDefault = { ...status, defaultSchoolCode: '' }
    expect(resolveInviteSchool('garbage-code', withoutDefault)).toBeNull()
    expect(resolveInviteSchool('', status)).toBeNull()
  })

  it('多校报名状态包含每校独立名额与前缀', () => {
    expect(status.schools).toHaveLength(2)
    expect(status.schools[0]).toMatchObject({
      key: 'SUFE',
      seatsRemaining: 1000,
      inviteCodePrefix: 'sufe-',
    })
    expect(status.defaultSchoolCode).toBe('SUFE')
  })

  it('不限量（seat_limit = 0）时剩余为 null', () => {
    expect(normalizeQuota({ seat_limit: 0, registered_users: 12 })).toMatchObject({
      unlimited: true,
      seatsRemaining: null,
      full: false,
    })
  })
})

describe('注册错误文案', () => {
  it('邀请码无效 / 已停用 / 本校名额已满使用不同文案', () => {
    const invalid = describeRegisterError({ code: 30012, message: '邀请码无效' })
    const disabled = describeRegisterError({ code: 30013, message: '邀请码已停用' })
    const schoolFull = describeRegisterError({ code: 30014, message: '本校名额已满' })
    const globalFull = describeRegisterError({ code: 30011, message: '名额已满' })

    expect(invalid).toContain('邀请码无效')
    expect(disabled).toContain('已停用')
    expect(schoolFull).toContain('本校名额已满')
    expect(globalFull).toContain('本轮公测名额已满')
    expect(new Set([invalid, disabled, schoolFull, globalFull]).size).toBe(4)
  })

  it('后端复用旧错误码时按 message 拆分停用与本校满额', () => {
    expect(describeRegisterError({ code: 30012, message: '邀请码已停用' })).toContain('已停用')
    expect(describeRegisterError({ code: 30011, message: '本校名额已满' })).toContain(
      '本校名额已满',
    )
  })
})
