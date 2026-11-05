/**
 * 用户画像接口（`GET/PATCH /api/v1/users/me`）
 * -------------------------------------------------
 * - 字段以后端 `ProfileUpdate` 为准：nickname / real_name / school / major /
 *   degree / graduation_year / city / target_industries / target_job_titles；
 * - 后端 `StrictModel` 禁止未知字段，因此 PATCH 只提交发生变化的字段；
 * - 后端用户模型没有 email，前端不提交该字段（TODO 待契约确认）。
 */
import { request } from './client'

/** 读取当前用户画像：失败时抛出可读 ApiError，由页面展示错误态 */
export async function getMyProfile() {
  const data = await request('/users/me')
  return data?.user || null
}

/** 更新画像：body 只包含变化字段 */
export async function updateMyProfile(patch) {
  const data = await request('/users/me', { method: 'PATCH', body: patch })
  return data?.user || null
}

/** 文本字段映射：表单键 → 接口字段 */
const TEXT_FIELDS = [
  ['nickname', 'nickname'],
  ['realName', 'real_name'],
  ['school', 'school'],
  ['major', 'major'],
  ['city', 'city'],
]

/** 目标岗位：字符串（逗号/顿号分隔）→ 最多 3 个的数组 */
export function parseJobTitles(value) {
  return String(value || '')
    .split(/[,，、]/)
    .map((item) => item.trim())
    .filter(Boolean)
    .slice(0, 3)
}

/**
 * 生成 PATCH 载荷：只提交与快照不同的字段，避免误清空未编辑的字段。
 * 空白文本按 null 提交（后端允许清空）；毕业年份为空时提交 null。
 */
export function buildProfilePatch(snapshot, form) {
  const patch = {}

  TEXT_FIELDS.forEach(([formKey, apiKey]) => {
    const next = String(form[formKey] ?? '').trim()
    const prev = String(snapshot[formKey] ?? '').trim()
    if (next !== prev) patch[apiKey] = next || null
  })

  const nextDegree = form.degree || null
  if (nextDegree !== (snapshot.degree || null)) patch.degree = nextDegree

  const nextYear = form.graduationYear === '' ? null : Number(form.graduationYear)
  if (nextYear !== (snapshot.graduationYear ?? null)) {
    patch.graduation_year = Number.isFinite(nextYear) ? nextYear : null
  }

  const nextTitles = parseJobTitles(form.targetJobTitles)
  const prevTitles = parseJobTitles(snapshot.targetJobTitles)
  if (nextTitles.join('|') !== prevTitles.join('|')) patch.target_job_titles = nextTitles

  return patch
}

/** 后端用户对象 → 个人中心视图模型（真实模式下替代 mock 的 /user-center） */
export function toCenterModel(user) {
  if (!user) return null
  const titles = user.target_job_titles || []
  return {
    profile: {
      name: user.nickname || '未命名用户',
      nickname: user.nickname || '',
      realName: user.real_name || '',
      school: user.school || '',
      major: user.major || '',
      degree: user.degree || '',
      graduationYear: user.graduation_year ?? null,
      city: user.city || '',
      targetRole: titles.join('、'),
      targetJobTitles: titles.join('、'),
      email: user.email || '',
      avatarText: (user.nickname || '同').slice(0, 1),
      studentId: user.student_id || '',
      phone: user.phone || '',
      completeness: user.profile_completeness ?? null,
    },
    quota: {
      label: '剩余额度',
      remaining: user.quota_remaining ?? null,
      total: null,
      unit: '次',
      note: user.entitlement_type ? `额度类型：${user.entitlement_type}` : '',
    },
    stats: [],
    notifications: [],
    friends: [],
    entitlement: null,
  }
}
