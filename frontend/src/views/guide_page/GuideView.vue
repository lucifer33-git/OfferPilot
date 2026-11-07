<template>
  <div class="page guide">
    <PageTitle
      title="使用说明"
      description="按模块说明能做什么、怎么用、开始前要准备什么。访客可以浏览，涉及生成、保存、发帖的操作需要登录。"
    >
      <template #actions>
        <el-button v-if="!loggedIn" type="primary" @click="goLogin">登录后使用</el-button>
        <el-button v-else @click="router.push({ name: 'user-center' })">完善个人资料</el-button>
      </template>
    </PageTitle>

    <div class="guide__layout">
      <nav class="surface-card guide__nav" aria-label="模块目录">
        <a
          v-for="(item, index) in MODULES"
          :key="item.id"
          :href="`#${item.id}`"
          class="guide__nav-link"
          @click.prevent="scrollTo(item.id)"
        >
          <span class="guide__nav-index">{{ pad(index + 1) }}</span>
          <span class="guide__nav-label">{{ item.title }}</span>
          <span v-if="item.adminOnly" class="guide__nav-badge">管理员</span>
        </a>
      </nav>

      <div class="guide__content">
        <section
          v-for="(item, index) in MODULES"
          :id="item.id"
          :key="item.id"
          class="surface-card guide__section"
        >
          <header class="guide__head">
            <span class="guide__index">{{ pad(index + 1) }}</span>
            <h2 class="guide__title">{{ item.title }}</h2>
            <span v-if="item.adminOnly" class="guide__badge is-admin">需要管理员</span>
            <span v-else-if="item.requiresAuth" class="guide__badge is-auth">需要登录</span>
            <span v-else-if="item.authNote" class="guide__badge">{{ item.authNote }}</span>
          </header>

          <p class="guide__what">{{ item.what }}</p>

          <div class="guide__grid">
            <div class="guide__block">
              <h3 class="guide__block-title">怎么用</h3>
              <ol class="guide__steps">
                <li v-for="(step, i) in item.how" :key="i">{{ step }}</li>
              </ol>
            </div>
            <div class="guide__block">
              <h3 class="guide__block-title">需要先准备</h3>
              <ul class="guide__preps">
                <li v-for="(prep, i) in item.prepare" :key="i">{{ prep }}</li>
              </ul>
            </div>
          </div>

          <div v-if="item.commands" class="guide__commands">
            <div v-for="cmd in item.commands" :key="cmd.cmd" class="guide__command">
              <div class="guide__command-text">
                <code class="guide__code">{{ cmd.cmd }}</code>
                <p class="guide__command-desc">{{ cmd.desc }}</p>
              </div>
              <button
                type="button"
                class="guide__copy"
                :aria-label="`复制命令 ${cmd.cmd}`"
                @click="copyCommand(cmd.cmd)"
              >
                <Copy :size="14" />
                复制
              </button>
            </div>
          </div>

          <p v-if="item.note" class="guide__note">{{ item.note }}</p>

          <div v-if="item.routeName" class="guide__cta-row">
            <button type="button" class="guide__cta" @click="openModule(item)">
              {{ item.ctaLabel }}
              <ArrowRight :size="16" />
            </button>
            <span v-if="item.requiresAuth && !loggedIn" class="guide__cta-hint">
              点击后会先提示登录
            </span>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 使用说明（公开页面）
 * -------------------------------------------------
 * 按功能模块组织「做什么 / 怎么用 / 需要先准备什么」，左侧为锚点目录。
 * 访客可直接阅读；需要登录的模块会标注，点击入口时走 useAuthGuard 的
 * 共享登录提示，登录后按 redirect 直接进入目标页面，不会先跳到报错。
 * 文案以当前实现为准：任务用状态下拉而不是 checkbox、链接导入仅管理员可用。
 */
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Copy } from 'lucide-vue-next'

import PageTitle from '@/components/common/PageTitle.vue'
import { isAdminUser } from '@/api/learningResources'
import { currentUser, getToken } from '@/composables/useAuth'
import { useAuthGuard } from '@/composables/useAuthGuard'

const router = useRouter()
const { requireAuth } = useAuthGuard()

const loggedIn = computed(() => Boolean(currentUser.value) || Boolean(getToken()))

const MODULES = [
  {
    id: 'dashboard',
    title: '数据看板',
    routeName: 'dashboard',
    ctaLabel: '打开数据看板',
    requiresAuth: true,
    what:
      '查看岗位市场的聚合分布：岗位类型、实习 / 应届 / 社招占比、学历与专业分布、技能需求 Top 10，以及样本量与数据口径。',
    how: [
      '从侧栏「数据仪表盘」进入，页面自动加载聚合数据。',
      '查看指标卡与分布图；某个维度没有数据时会自动隐藏，不会把缺失显示成 0。',
      '页面底部「数据来源」条说明样本来源、样本量、企业覆盖范围与统计口径。',
    ],
    prepare: ['登录账号后即可查看，不需要先填个人资料。'],
    note: '只提供聚合统计，不展示具体岗位或公司，也不提供投递入口；薪资字段未采集时全页不显示薪资统计。',
  },
  {
    id: 'study-plan',
    title: '学习规划',
    routeName: 'study-plan',
    ctaLabel: '打开学习规划',
    requiresAuth: true,
    what:
      '按规划周期和目标岗位生成分阶段的周任务；任务可以标记进度，计划详情会给出按目标匹配的推荐学习资源。',
    how: [
      '在「学习规划」页填写目标岗位，选择 2 / 4 / 6 / 8 周周期，点创建（会消耗一次生成额度）。',
      '创建后打开计划详情，按周查看任务；在任务右侧的状态下拉里标为「进行中」或「已完成」，整份进度条会自动更新。',
      '计划详情底部的「推荐资源」区按计划目标匹配资源，点卡片可查看详情。',
    ],
    prepare: ['登录账号', '建议先在个人中心完善画像与目标岗位，任务会按技能差距生成。'],
    note: '未配置模型密钥时，后端会降级为模板化的分阶段任务，正文仍然完整，不会得到空白计划。',
  },
  {
    id: 'resume',
    title: '简历生成',
    routeName: 'resume-layout',
    ctaLabel: '打开简历排版',
    requiresAuth: true,
    what: '用个人资料生成可导出的简历：选模板 → 生成 → 导出 PDF 或下载 LaTeX 源文件。',
    how: [
      '先在「个人中心」补齐学校、专业、经历、项目与技能。',
      '进入「简历排版」，在「选择模板」里点选一张模板卡片。',
      '点右上角「生成简历」，等待排队与编译状态；完成后可「导出 PDF」或「下载 .tex」。',
    ],
    prepare: ['登录账号', '至少填写学校与专业'],
    note:
      '资料完整度低于 60% 时，生成按钮上方会提示「简历内容可能不完整」；点生成会弹一次确认，确认后仍可继续，不会被拦截。',
  },
  {
    id: 'job-report',
    title: '求职报告',
    routeName: 'job-report',
    ctaLabel: '打开求职报告',
    requiresAuth: true,
    what: '按目标岗位生成求职匹配报告，展示薪资参考、技能要求与风险提示，并支持导出 PDF。',
    how: [
      '在「求职报告」页填写目标岗位与关注维度，提交后进入生成队列。',
      '生成中可查看任务进度；完成后打开报告详情。',
      '在报告页点「导出 PDF」；报告还在生成时会提示「报告正在生成中，请稍后再试」。',
    ],
    prepare: ['登录账号', '想提高匹配准确度，先完善个人资料与目标岗位'],
  },
  {
    id: 'resources',
    title: '学习资源',
    routeName: 'study-plan',
    ctaLabel: '去学习规划页看资源',
    requiresAuth: false,
    authNote: '从链接导入仅管理员',
    what: '按分类、标签和关键词浏览站内文档与外部链接资源；管理员可以把公开网页导入成学习资源。',
    how: [
      '在「学习规划」页的资源区或计划详情的「推荐资源」里浏览。',
      '用分类、标签、关键词筛选，点卡片打开详情抽屉，阅读正文与原文链接。',
      '管理员在资源区点「从链接导入」，粘贴 http(s) 公开页面地址，后端会抓取正文并转为 markdown；普通账号看不到该入口。',
    ],
    prepare: ['从链接导入需要 ADMIN 角色', '导入仅支持公开可访问页面，需登录或付费的内容无法抓取'],
    note:
      '「从链接导入」仅管理员可见可用，普通账号不会看到入口；即使绕过入口调用接口，也会提示「需要管理员权限」。导入结果先保存为「待整理」草稿，管理员发布后才会出现在资源列表。',
  },
  {
    id: 'community',
    title: '交流社区',
    routeName: 'community',
    ctaLabel: '去交流社区',
    requiresAuth: false,
    authNote: '发帖与评论需登录',
    what: '浏览帖子、发帖与评论；提交的内容会经过自动内容审核。',
    how: [
      '从侧栏「交流社区」进入，列表展示已发布内容。',
      '点「发帖」填写标题与正文；在帖子详情底部写评论。',
      '被判定为待审核的内容会标记「待审核」，只有自己可见；被判定不通过的内容会直接提示原因。',
    ],
    prepare: ['访客可以浏览；发帖、评论需要登录账号'],
    note: '审核结果是 allow / flag / block 三态：allow 直接发布；flag 进入待审、仅作者本人可见；block 直接拦截并返回可读原因。',
  },
  {
    id: 'agent',
    title: 'AI 助手',
    what: '页面右上角的「AI 助手」面板提供四个命令，用于查命令、查技能缺口、查数据口径和查学习资源。',
    how: [
      '点顶部工具栏的星形「AI 助手」按钮，展开右侧面板。',
      '在输入框输入以 / 开头的命令并发送；下面的示例可以直接复制。',
    ],
    prepare: ['/help、/metric、/resources 不需要登录；/gaps 需要登录后使用'],
    note: '非命令的自由问答接口尚未发布，会提示暂不可用；助手不会编造回答。',
    commands: [
      { cmd: '/help', desc: '查看全部可用命令；带关键词时检索知识库，例如 /help 薪资' },
      { cmd: '/gaps', desc: '查看画像与目标岗位的技能缺口（需要登录）' },
      { cmd: '/metric 薪资', desc: '查询数据口径；可用指标：薪资、样本量、匹配度、覆盖率' },
      { cmd: '/resources Python', desc: '查询某个技能的学习资源；示例技能：Python、SQL、面试准备' },
    ],
  },
  {
    id: 'admin',
    title: '管理员：资源管理',
    routeName: 'admin-resources',
    ctaLabel: '进入资源管理',
    requiresAuth: true,
    adminOnly: true,
    what:
      '管理员专用页面：查看草稿 / 已发布 / 已归档资源，新建、编辑、发布、下架，并支持从 md 文件批量导入。',
    how: [
      '用 ADMIN 角色账号登录后，侧栏「账户」分组会出现「资源管理」入口。',
      '草稿只在管理页可见；点「发布」后立即出现在前台资源列表。',
      '点「下架」后立即从前台移除，资源仍保留在管理页，可以再次发布。',
    ],
    prepare: ['ADMIN 角色账号；普通账号看不到入口，路由也会二次校验'],
  },
]

function pad(value) {
  return String(value).padStart(2, '0')
}

function scrollTo(id) {
  const target = document.getElementById(id)
  target?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

async function copyCommand(text) {
  // HTTP（非安全上下文）下 navigator.clipboard 不存在，直接调用会抛错，这里做两级兜底
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text)
      ElMessage.success(`已复制：${text}`)
      return
    } catch {
      // 落到下面的 execCommand 兜底
    }
  }
  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', '')
  textarea.style.position = 'fixed'
  textarea.style.opacity = '0'
  document.body.appendChild(textarea)
  textarea.select()
  const copied = document.execCommand('copy')
  document.body.removeChild(textarea)
  if (copied) {
    ElMessage.success(`已复制：${text}`)
  } else {
    ElMessage.error('当前浏览器不允许自动复制，请手动选中命令文本复制')
  }
}

function goLogin() {
  router.push({ name: 'login', query: { redirect: '/guide' } })
}

/** 需要登录的入口走共享提示；已登录直接跳转，管理员入口再做一次角色判断 */
function openModule(item) {
  if (item.adminOnly && loggedIn.value && !isAdminUser(currentUser.value)) {
    ElMessage.info('「资源管理」仅对管理员开放')
    return
  }
  requireAuth(
    () => {
      if (item.adminOnly && !isAdminUser(currentUser.value)) {
        ElMessage.info('「资源管理」仅对管理员开放')
        return
      }
      router.push({ name: item.routeName })
    },
    { redirectTo: router.resolve({ name: item.routeName }).fullPath },
  )
}
</script>

<style scoped>
.guide__layout {
  display: grid;
  grid-template-columns: 200px minmax(0, 1fr);
  gap: var(--space-4);
  align-items: start;
}

.guide__nav {
  position: sticky;
  top: var(--space-4);
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-2);
}

.guide__nav-link {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 8px 10px;
  border-radius: var(--radius-control);
  color: var(--color-label-secondary);
  font-size: 13px;
  line-height: 18px;
  text-decoration: none;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.guide__nav-link:hover {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
}

.guide__nav-index {
  color: var(--color-label-tertiary);
  font-family: var(--font-mono);
  font-size: 11px;
}

.guide__nav-label {
  flex: 1;
}

.guide__nav-badge {
  padding: 1px 6px;
  border-radius: 999px;
  background-color: color-mix(in srgb, var(--color-accent) 12%, transparent);
  color: var(--color-accent);
  font-size: 10px;
}

.guide__content {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.guide__section {
  padding: var(--space-5);
  scroll-margin-top: var(--space-4);
}

.guide__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}

.guide__index {
  color: var(--color-label-tertiary);
  font-family: var(--font-mono);
  font-size: 12px;
}

.guide__title {
  margin: 0;
  font-size: 20px;
  line-height: 26px;
  font-weight: 600;
  color: var(--color-label);
}

.guide__badge {
  padding: 2px 8px;
  border-radius: 999px;
  background-color: var(--color-fill-secondary);
  color: var(--color-label-secondary);
  font-size: 11px;
}

.guide__badge.is-auth {
  background-color: color-mix(in srgb, var(--color-warning) 12%, transparent);
  color: var(--color-warning);
}

.guide__badge.is-admin {
  background-color: color-mix(in srgb, var(--color-accent) 12%, transparent);
  color: var(--color-accent);
}

.guide__what {
  margin: 0 0 var(--space-4);
  font-size: 14px;
  line-height: 22px;
  color: var(--color-label);
}

.guide__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
  gap: var(--space-4);
}

.guide__block {
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-nested-card);
  background-color: var(--color-fill-secondary);
}

.guide__block-title {
  margin: 0 0 var(--space-2);
  font-size: 12px;
  line-height: 16px;
  font-weight: 600;
  color: var(--color-label-secondary);
}

.guide__steps,
.guide__preps {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label);
}

.guide__preps {
  list-style: disc;
}

.guide__steps li::marker,
.guide__preps li::marker {
  color: var(--color-label-tertiary);
}

.guide__commands {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin-top: var(--space-4);
}

.guide__command {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-control);
}

.guide__command-text {
  min-width: 0;
}

.guide__code {
  display: inline-block;
  padding: 2px 6px;
  border-radius: 6px;
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 18px;
}

.guide__command-desc {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-secondary);
}

.guide__copy {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  padding: 4px 10px;
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-control);
  background: transparent;
  color: var(--color-label-secondary);
  font-size: 12px;
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.guide__copy:hover {
  background-color: var(--color-fill-secondary);
  color: var(--color-label);
}

.guide__note {
  margin: var(--space-4) 0 0;
  padding-left: var(--space-3);
  border-left: 2px solid color-mix(in srgb, var(--color-accent) 45%, transparent);
  font-size: 12px;
  line-height: 19px;
  color: var(--color-label-secondary);
}

.guide__cta-row {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-4);
}

.guide__cta {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 14px;
  border: none;
  border-radius: var(--radius-control);
  background-color: var(--color-accent);
  color: #fff;
  font-size: 13px;
  line-height: 18px;
  cursor: pointer;
  transition: opacity 0.16s ease;
}

.guide__cta:hover {
  opacity: 0.86;
}

.guide__cta-hint {
  font-size: 11px;
  color: var(--color-label-tertiary);
}

@media (max-width: 960px) {
  .guide__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .guide__nav {
    position: static;
    flex-direction: row;
    overflow-x: auto;
  }

  .guide__nav-link {
    flex-shrink: 0;
  }

  .guide__grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .guide__section {
    padding: var(--space-4);
  }
}
</style>
