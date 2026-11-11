/**
 * 用户画像接口（`GET/PATCH /api/v1/users/me`）
 * -------------------------------------------------
 * - 字段以后端 `ProfileUpdate` 为准：nickname / real_name / major /
 *   degree / graduation_year / city / target_industries / target_job_titles；
 * - 学校由注册邀请码决定，是只读属性：后端返回映射后的中文名，
 *   PATCH 不接受 `school`（传了会返回 422/10001），因此不进入提交载荷；
 * - 后端 `StrictModel` 禁止未知字段，因此 PATCH 只提交发生变化的字段；
 * - 后端用户模型没有 email，前端不提交该字段（TODO 待契约确认）。
 */
import { schoolDisplayName } from '@/constants/schools'

import { request } from './client'

/** 额度类型展示名：避免把内部枚举（如 SUFE_FREE）直接展示给三校用户 */
const ENTITLEMENT_LABELS = {
  SUFE_FREE: '公测免费额度',
  STANDARD: '标准额度',
}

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

/* ---------------- 教育经历 / 项目经历 / 技能（画像子资源） ---------------- */
/* 契约：backend/docs/api/01-user-api.md §3.5–3.13，字段名与校验以后端为准。 */

export async function listEducations() {
  const data = await request('/users/me/educations')
  return data?.items || []
}

export async function createEducation(payload) {
  const data = await request('/users/me/educations', { method: 'POST', body: payload })
  return data?.education || null
}

export async function updateEducation(id, payload) {
  const data = await request(`/users/me/educations/${id}`, { method: 'PATCH', body: payload })
  return data?.education || null
}

export function deleteEducation(id) {
  return request(`/users/me/educations/${id}`, { method: 'DELETE' })
}

export async function listProjects() {
  const data = await request('/users/me/projects')
  return data?.items || []
}

export async function createProject(payload) {
  const data = await request('/users/me/projects', { method: 'POST', body: payload })
  return data?.project || null
}

export async function updateProject(id, payload) {
  const data = await request(`/users/me/projects/${id}`, { method: 'PATCH', body: payload })
  return data?.project || null
}

export function deleteProject(id) {
  return request(`/users/me/projects/${id}`, { method: 'DELETE' })
}

/** 技能为覆盖式更新：提交全量 `[{name, level}]`，后端先删后插 */
export async function replaceSkills(skills) {
  const data = await request('/users/me/skills', { method: 'PUT', body: { skills } })
  return data?.skills || []
}

/** 子资源写接口的错误码 → 可读文案（不展示服务端原始报错） */
export function describeProfileError(error) {
  if (error?.code === 10001) return '字段格式不正确，请检查填写内容'
  if (error?.code === 10002) return '记录不存在或已被删除，请刷新后重试'
  if (error?.code === 10003) return error.message || '数量已达上限，请先删除已有记录'
  if (error?.code === 10004) return '操作过于频繁，请稍后再试'
  return error?.message || '操作失败，请稍后重试'
}

/** 文本字段映射：表单键 → 接口字段（学校只读，不在此列） */
const TEXT_FIELDS = [
  ['nickname', 'nickname'],
  ['realName', 'real_name'],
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
  const skills = Array.isArray(user.skills)
    ? user.skills
        .filter((item) => item?.name)
        .map((item) => ({ name: String(item.name), level: item.level || 'BEGINNER' }))
    : []
  return {
    profile: {
      name: user.nickname || '未命名用户',
      nickname: user.nickname || '',
      realName: user.real_name || '',
      // 学校名统一走 constants/schools.js 映射；school_code 缺失时才用后端回退值
      school: schoolDisplayName(user.school_code, user.school || ''),
      schoolCode: user.school_code || '',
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
      /** 技能随 `GET /users/me` 返回，供「简历资料」技能编辑初始化 */
      skills,
    },
    quota: {
      label: '剩余额度',
      remaining: user.quota_remaining ?? null,
      total: null,
      unit: '次',
      // 今日签到状态来自 GET /users/me，刷新后按钮据此显示「今日已签到」
      checkedInToday: user.checked_in_today === true,
      note: ENTITLEMENT_LABELS[user.entitlement_type] ? `额度类型：${ENTITLEMENT_LABELS[user.entitlement_type]}` : '',
    },
    stats: [],
    notifications: [],
    friends: [],
    entitlement: null,
  }
}
