<template>
  <div class="page guide">
    <PageTitle
      title="使用说明"
      description="第一次使用？先看「公测与学校」：邀请码怎么对应学校、学号格式与名额；再按模块查看具体操作。访客可以浏览，涉及生成、保存、提交反馈的操作按页面提示登录。"
    >
      <template #actions>
        <el-button v-if="!loggedIn" type="primary" @click="goRegister">学号注册</el-button>
        <el-button v-if="!loggedIn" @click="goLogin">登录后使用</el-button>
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

          <p v-if="item.policy" class="guide__policy">{{ item.policy }}</p>

          <p class="guide__what">{{ item.what }}</p>

          <!-- 公测与学校：学校、名额、邀请码前缀、学号规则均来自公开报名状态，不在文案里写死 -->
          <div v-if="item.type === 'schools'" class="guide__schools">
            <template v-if="statusState === 'loading'">
              <p class="guide__inline-text">正在读取各校名额…</p>
            </template>
            <template v-else-if="schools.length">
              <article v-for="school in schools" :key="school.key" class="guide__school">
                <header class="guide__school-head">
                  <h3 class="guide__school-name">{{ school.name }}</h3>
                  <span class="guide__school-quota">{{ school.quotaText }}</span>
                </header>
                <dl class="guide__school-facts">
                  <div class="guide__school-fact">
                    <dt>邀请码</dt>
                    <dd>{{ school.prefixText }}</dd>
                  </div>
                  <div class="guide__school-fact">
                    <dt>学号格式</dt>
                    <dd>{{ school.ruleText }}</dd>
                  </div>
                  <div class="guide__school-fact">
                    <dt>示例</dt>
                    <dd class="guide__school-example">{{ school.example }}</dd>
                  </div>
                </dl>
              </article>
            </template>
            <p v-else class="guide__inline-text">{{ schoolFallbackText }}</p>

            <p v-if="overallQuotaText" class="guide__school-total">{{ overallQuotaText }}</p>
            <p v-else-if="statusState === 'unavailable'" class="guide__inline-text">
              实时名额暂不可用，注册页仍可提交，最终以后端校验为准。
            </p>
          </div>

          <div v-if="item.how?.length || item.prepare?.length" class="guide__grid">
            <div v-if="item.how?.length" class="guide__block">
              <h3 class="guide__block-title">怎么用</h3>
              <ol class="guide__steps">
                <li v-for="(step, i) in item.how" :key="i">{{ step }}</li>
              </ol>
            </div>
            <div v-if="item.prepare?.length" class="guide__block">
              <h3 class="guide__block-title">需要先准备</h3>
              <ul class="guide__preps">
                <li v-for="(prep, i) in item.prepare" :key="i">{{ prep }}</li>
              </ul>
            </div>
          </div>

          <div v-if="item.faqs?.length" class="guide__faq">
            <div v-for="faq in item.faqs" :key="faq.q" class="guide__faq-item">
              <h3 class="guide__faq-q">{{ faq.q }}</h3>
              <p class="guide__faq-a">{{ faq.a }}</p>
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
 * 面向第一次使用的外校同学：先讲清公测规则（邀请码对应学校、分校学号格式、
 * 名额查看），再按模块说明「做什么 / 怎么用 / 需要先准备什么」，最后是常见问题。
 * 学校名单、邀请码前缀、名额与学号规则都从 `registration-status` 与
 * `constants/schools.js` 读取，不在文案里写死，后台调整后页面自动跟随。
 * 访客可直接阅读；需要登录的模块会标注，点击入口时走 useAuthGuard 的
 * 共享登录提示，登录后按 redirect 直接进入目标页面，不会先跳到报错。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Copy } from 'lucide-vue-next'

import PageTitle from '@/components/common/PageTitle.vue'
import { isAdminUser } from '@/api/learningResources'
import { getRegistrationStatus } from '@/api/registrationStatus'
import { currentUser, getToken } from '@/composables/useAuth'
import { useAuthGuard } from '@/composables/useAuthGuard'
import { getStudentIdRule } from '@/constants/schools'

const router = useRouter()
const { requireAuth } = useAuthGuard()

const loggedIn = computed(() => Boolean(currentUser.value) || Boolean(getToken()))

/* ---------- 分校信息：实时读取，不在页面里写死 ---------- */

const status = ref(null)
/** loading：读取中 / ready：已拿到 / unavailable：接口失败或字段缺失 */
const statusState = ref('loading')

const schools = computed(() => {
  const list = status.value?.schools || []
  return list.map((school) => {
    const rule = getStudentIdRule(school.key)
    return {
      key: school.key || school.name,
      name: school.name || school.key,
      quotaText: quotaText(school),
      // 邀请码只展示接口下发的前缀；完整邀请码由本校组织者发放
      prefixText: school.inviteCodePrefix
        ? `以 ${school.inviteCodePrefix} 开头的邀请码`
        : '以本校发放的邀请码为准',
      ruleText: rule.ruleText,
      example: rule.example,
    }
  })
})

const overallQuotaText = computed(() => {
  const data = status.value
  if (!data) return ''
  if (data.unlimited) return '全部学校名额不限量'
  if (data.seatLimit != null && data.seatsRemaining != null) {
    return `全部学校合计：剩余 ${data.seatsRemaining} / ${data.seatLimit}`
  }
  return ''
})

const schoolFallbackText = computed(() =>
  statusState.value === 'loading'
    ? '正在读取各校名额…'
    : '当前报名状态未下发分校信息，学校识别与名额以注册页显示为准。',
)

function quotaText(school) {
  if (school.unlimited) return '名额不限量'
  if (school.seatLimit != null && school.seatsRemaining != null) {
    return `剩余 ${school.seatsRemaining} / ${school.seatLimit}`
  }
  if (school.seatsRemaining != null) return `剩余 ${school.seatsRemaining}`
  return '实时名额暂不可用'
}

async function loadRegistrationStatus() {
  try {
    const data = await getRegistrationStatus()
    status.value = data
    statusState.value = data ? 'ready' : 'unavailable'
  } catch {
    status.value = null
    statusState.value = 'unavailable'
  }
}

onMounted(loadRegistrationStatus)

/* ---------- 模块说明 ---------- */

const MODULES = [
  {
    id: 'beta',
    title: '公测与学校',
    type: 'schools',
    authNote: '实时读取',
    what:
      '本轮公测按学校独立开放：邀请码决定你注册到哪所学校，每所学校有独立名额。下面的学校、邀请码前缀、名额与学号格式都从公开报名状态实时读取，不写死在文案里。',
    how: [
      '打开「学号注册」，先填本校发放的邀请码；页面按邀请码前缀识别学校，并显示本校剩余名额。',
      '再填学号：页面按识别到的学校即时提示格式和位数；最终以后端校验为准。',
      '名额看两处：注册页顶部是全部学校合计，输入邀请码后显示本校余量；名额用完会提示「本校名额已满」或「本轮公测名额已满」。',
    ],
    prepare: ['本校发放的邀请码', '本人学号（10 位数字，各校格式见上方卡片）'],
    note:
      '无学校前缀的老邀请码会按默认学校识别；邀请码是否有效仍以后端提交结果为准，页面只负责展示对应学校与名额。',
  },
  {
    id: 'register',
    title: '注册流程',
    authNote: '无需短信验证码',
    routeName: 'register',
    ctaLabel: '去注册',
    what: '凭邀请码 + 学号注册，不需要短信验证码；注册成功后自动登录。',
    how: [
      '打开「学号注册」，先填邀请码，确认页面识别出的学校与本校名额正确。',
      '填学号：位数不足时提示还差几位；跨校组合（用一所学校的邀请码配另一所学校的学号）会在提交前被拦下。',
      '设置密码：8–64 位，同时包含字母和数字，且不能与学号相同；昵称可选。',
      '勾选同意《用户协议与隐私政策》后提交；成功会自动登录并回到原页面。',
    ],
    prepare: ['本校发放的邀请码', '本人学号', '一个能记住的密码'],
    note:
      '「该学号已注册或不在本次公测名单」是同一条提示，后端刻意不区分原因以避免学号枚举；已注册请直接登录，确认未注册再联系本校管理员核对名单。',
  },
  {
    id: 'resume',
    title: '简历生成',
    routeName: 'resume-layout',
    ctaLabel: '打开简历排版',
    requiresAuth: true,
    policy: '注册后 14 天内生成简历免费，不消耗额度（额度以用户中心与简历页显示为准）。',
    what:
      '用个人资料生成可导出的简历：选模板 → 生成 → 下载 PDF 或 LaTeX 源文件（.tex）。',
    how: [
      '先在「个人中心」补齐学校、专业、经历、项目与技能；目标岗位也在个人中心维护。',
      '进入「简历排版」，在「选择模板」里点选一张模板卡片。',
      '点右上角「生成简历」，状态会显示排队中、生成中、已完成；超过 60 秒会提示超时，可重试。',
      '完成后点「导出 PDF」或「下载 .tex」，两个文件各自独立下载。',
    ],
    prepare: ['登录账号', '至少填写学校与专业'],
    note:
      '资料完整度低于 60% 时，生成按钮上方会提示「简历内容可能不完整」；点生成会弹一次确认，确认后仍可继续，不会被拦截。重试会使用新的幂等键，不会重复扣额度。.tex 可以用本地 LaTeX 环境编译，也可以自己微调后重新导出。',
  },
  {
    id: 'study-plan',
    title: '学习规划',
    routeName: 'study-plan',
    ctaLabel: '打开学习规划',
    requiresAuth: true,
    what:
      '按目标岗位与技能差距拆分知识点；每个知识点包含总结、要点与练习，可标记进度，计划详情会给出按目标匹配的推荐学习资源。',
    how: [
      '建议先在「个人中心」完善画像与目标岗位，知识点会按技能差距生成。',
      '在「学习规划」页填写目标岗位，点创建。',
      '创建后打开计划详情，按知识点查看总结与练习；展开答案解析自测，在知识点下方把状态标为「进行中」或「已完成」，整份进度条会自动更新。',
      '计划详情底部的「推荐资源」区按计划目标匹配资源，点卡片可查看详情。',
    ],
    prepare: ['登录账号', '推荐先完善个人画像与目标岗位'],
    note:
      '创建计划会消耗一次生成额度，具体以页面显示的额度为准；未配置模型密钥时，后端会从站内学习资源中抽取知识点作为模板兜底，正文仍然完整。',
  },
  {
    id: 'resources',
    title: '学习资源',
    routeName: 'study-plan',
    ctaLabel: '去学习规划页看资源',
    requiresAuth: false,
    authNote: '游客可浏览',
    what:
      '按分类、标签和关键词浏览站内原创学习文档与外部链接资源；管理员可以把公开网页导入成学习资源。',
    how: [
      '在「学习规划」页的资源区或计划详情的「推荐资源」里浏览。',
      '用分类、标签、关键词筛选，点卡片打开详情，阅读正文与原文链接。',
      '管理员在资源区点「从链接导入」，粘贴 http(s) 公开页面地址，后端会抓取正文并转为 markdown。',
    ],
    prepare: ['游客可直接浏览', '从链接导入需要管理员角色'],
    note:
      '「从链接导入」仅管理员可见可用；导入仅支持公开可访问页面，需登录或付费的内容无法抓取。导入结果先保存为「待整理」草稿，管理员发布后才出现在资源列表。',
  },
  {
    id: 'dashboard',
    title: '数据看板与口径',
    routeName: 'dashboard',
    ctaLabel: '打开数据看板',
    requiresAuth: true,
    what:
      '查看岗位市场的聚合分布：岗位类型、实习 / 应届 / 社招占比、学历与专业分布、技能需求 Top 10。',
    how: [
      '从侧栏「数据仪表盘」进入，页面自动加载聚合数据。',
      '查看指标卡与分布图；某个维度没有数据时会自动隐藏，不会把缺失显示成 0。',
      '页面底部「数据来源」条说明样本来源、样本量、企业覆盖范围与统计时间；以来源条为准，本文不写死具体数字。',
    ],
    prepare: ['登录账号后即可查看，不需要先填个人资料。'],
    note:
      '数据来自公开校招岗位信息的聚合统计，只展示分布与结构，不展示具体岗位或公司，也不提供投递入口；薪资字段未采集时全页不显示薪资统计。',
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
    what: '页面右上角的「AI 助手」面板提供四个命令，用于查命令、查技能缺口、查数据口径和查学习资源；也可以直接输入问题自由问答。',
    how: [
      '点顶部工具栏的星形「AI 助手」按钮，展开右侧面板。',
      '在输入框输入以 / 开头的命令并发送；下面的示例可以直接复制。',
      '不以前缀开头的内容按自由问答处理，由「模型设置」中的模型回答；会话刷新后自动恢复。',
    ],
    prepare: ['/help、/metric、/resources 不需要登录；/gaps 需要登录后使用'],
    note: '自由问答需要先在「模型设置」配置模型，未配置时会引导前往设置；失败轮次不写入历史，助手不会编造回答。',
    commands: [
      { cmd: '/help', desc: '查看全部可用命令；带关键词时检索知识库，例如 /help 薪资' },
      { cmd: '/gaps', desc: '查看画像与目标岗位的技能缺口（需要登录）' },
      { cmd: '/metric 薪资', desc: '查询数据口径；可用指标：薪资、样本量、匹配度、覆盖率' },
      { cmd: '/resources Python', desc: '查询某个技能的学习资源；示例技能：Python、SQL、面试准备' },
    ],
  },
  {
    id: 'feedback',
    title: '反馈入口',
    routeName: 'feedback',
    ctaLabel: '去提交反馈',
    requiresAuth: false,
    authNote: '游客可提交',
    what:
      '功能建议、问题反馈、内容纠错都欢迎；提交时会自动记录你当时所在的页面路径，便于定位问题。',
    how: [
      '从侧栏「反馈」进入，选择类型并填写内容（至少 5 个字）；联系方式可选。',
      '游客提交后只显示回执编号；登录后可在同页「我的反馈」查看处理状态。',
      '同一联系方式短时间重复提交会被去重，提示「请勿重复操作」。',
    ],
    prepare: ['无需登录即可提交', '想查看处理进度需要先登录'],
    note:
      '处理状态为待处理 / 处理中 / 已解决 / 已关闭；内容疑似垃圾信息会被拦截并给出可读原因。',
  },
  {
    id: 'faq',
    title: '常见问题',
    type: 'faq',
    authNote: '外校同学常见',
    what: '按页面实际提示对照排查；这里的文案与注册页、简历页保持一致。',
    faqs: [
      {
        q: '提示「邀请码无效」怎么办？',
        a: '先核对邀请码是否为本校组织者发放、有没有多余空格。邀请码前缀决定学校；仍无法识别时请联系发放人确认是否为本轮有效的邀请码。',
      },
      {
        q: '提示「邀请码已停用」怎么办？',
        a: '该邀请码已失效，请向发放人索取新的邀请码；重复提交同一个已停用的码不会成功。',
      },
      {
        q: '提示「本校名额已满」或「本轮公测名额已满」怎么办？',
        a: '名额按学校独立计算。看到「本校名额已满」说明你所在学校这一批已用完；「本轮公测名额已满」说明全部学校合计已用完。两者都需要等下一批开放。',
      },
      {
        q: '提示「学号格式不正确」怎么办？',
        a: '学号格式按邀请码识别出的学校判定，各校规则不同（见「公测与学校」卡片）。常见原因是用了别的学校的学号，或位数不对：位数不足时页面会提示还差几位，补满后重新检查。',
      },
      {
        q: '为什么我的学号不被识别？',
        a: '先确认邀请码对应的学校与你的学号是否属于同一所学校；学校由邀请码决定，不能跨校组合。若邀请码与学校都对，仍提示不通过，请联系本校管理员核对名单。',
      },
      {
        q: '提示「该学号已注册或不在本次公测名单」怎么办？',
        a: '如果之前注册过，请直接回登录页用学号登录；如果确认没注册过，请联系本校管理员核对该学号是否在本轮名单内。',
      },
      {
        q: '注册成功后没有自动登录？',
        a: '正常情况下注册成功会自动登录。若浏览器拦截了跳转或页面停在注册页，回登录页用学号 + 密码登录即可。',
      },
      {
        q: '生成简历一直在排队 / 生成中？',
        a: '生成是异步任务：排队中说明在等编译资源，生成中是 LaTeX 正在编译，通常很快完成。超过 60 秒仍未完成会提示超时，可以点「重新生成」；重试不会重复扣额度。',
      },
      {
        q: '简历生成了，但下载没有反应？',
        a: 'PDF 与 .tex 需要生成成功后才能下载，两个入口各自独立。若点击没反应，检查浏览器是否拦截了下载，或换一个浏览器重试。',
      },
      {
        q: '简历生成真的免费吗？',
        a: '注册后 14 天内生成简历免费、不消耗额度；14 天之后按页面显示的额度执行。以用户中心与简历页的额度提示为准。',
      },
      {
        q: '为什么数据看板没有具体岗位？',
        a: '平台只做岗位市场的聚合统计，不发布岗位、不接收投递，也不提供企业联系方式；看板展示的是分布与结构，不是岗位列表。',
      },
    ],
  },
  {
    id: 'admin',
    title: '资源管理',
    routeName: 'admin-resources',
    ctaLabel: '进入资源管理',
    requiresAuth: true,
    adminOnly: true,
    what:
      '管理员专用页面：查看草稿 / 已发布 / 已归档资源，新建、编辑、发布、下架，并支持从 md 文件批量导入。',
    how: [
      '用管理员角色（SCHOOL_ADMIN / SUPER_ADMIN）登录后，侧栏「账户」分组会出现「资源管理」入口。',
      '草稿只在管理页可见；点「发布」后立即出现在前台资源列表。',
      '点「下架」后立即从前台移除，资源仍保留在管理页，可以再次发布。',
    ],
    prepare: ['管理员角色账号；普通账号看不到入口，路由也会二次校验'],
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

function goRegister() {
  router.push({ name: 'register', query: { redirect: '/guide' } })
}

/** 无需登录的入口直接进入；需要登录的走共享提示；管理员入口再做一次角色判断 */
function openModule(item) {
  if (item.adminOnly && loggedIn.value && !isAdminUser(currentUser.value)) {
    ElMessage.info('「资源管理」仅对管理员开放')
    return
  }
  if (!item.requiresAuth) {
    router.push({ name: item.routeName })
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
  max-height: calc(100vh - var(--space-4) * 2);
  padding: var(--space-2);
  overflow-y: auto;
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

.guide__policy {
  margin: 0 0 var(--space-3);
  padding: 8px 12px;
  border-radius: var(--radius-control);
  background-color: color-mix(in srgb, var(--color-accent) 9%, transparent);
  color: var(--color-label);
  font-size: 13px;
  line-height: 20px;
}

.guide__what {
  margin: 0 0 var(--space-4);
  font-size: 14px;
  line-height: 22px;
  color: var(--color-label);
}

/* ---------- 公测与学校（实时读取） ---------- */

.guide__schools {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.guide__school {
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-separator);
  border-radius: var(--radius-nested-card);
}

.guide__school-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
}

.guide__school-name {
  margin: 0;
  font-size: 15px;
  line-height: 21px;
  font-weight: 600;
  color: var(--color-label);
}

.guide__school-quota {
  padding: 2px 8px;
  border-radius: 999px;
  background-color: var(--color-fill-secondary);
  color: var(--color-label-secondary);
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 16px;
}

.guide__school-facts {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
}

.guide__school-fact {
  display: flex;
  gap: var(--space-2);
  font-size: 13px;
  line-height: 19px;
}

.guide__school-fact dt {
  flex-shrink: 0;
  width: 64px;
  color: var(--color-label-tertiary);
}

.guide__school-fact dd {
  margin: 0;
  color: var(--color-label-secondary);
}

.guide__school-example {
  font-family: var(--font-mono);
  font-size: 12px;
}

.guide__school-total {
  margin: 0;
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.guide__inline-text {
  margin: 0;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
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

/* ---------- 常见问题 ---------- */

.guide__faq {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.guide__faq-item {
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-nested-card);
  background-color: var(--color-fill-secondary);
}

.guide__faq-q {
  margin: 0 0 6px;
  font-size: 14px;
  line-height: 20px;
  font-weight: 600;
  color: var(--color-label);
}

.guide__faq-a {
  margin: 0;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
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
    max-height: none;
    overflow-x: auto;
    overflow-y: visible;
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
