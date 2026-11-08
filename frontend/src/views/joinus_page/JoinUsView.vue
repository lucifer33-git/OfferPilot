<template>
  <div class="page page--editorial join">
    <PageTitle
      eyebrow="Join Us · 团队招募与合作"
      title="上财学生团队做的求职辅助产品，正在公测。"
      description="把岗位数据、学习规划与求职报告连成一条能执行的路径，和 OfferPilot 一起把它做完。"
    >
      <template #actions>
        <el-button type="primary" round size="large" @click="scrollToApply">我要加入</el-button>
      </template>
    </PageTitle>

    <p class="join__hero-note">学生团队作品，不承诺报酬；当前以课程、毕设与社团共建为主。</p>

    <section class="join__section">
      <h2 class="text-title-2 join__heading">我们是谁</h2>
      <p class="join__body">
        OfferPilot 是一个由上海财经大学学生维护的求职辅助产品：抓取并统计公开岗位样本，
        帮同学看清技能缺口，再把学习规划和求职报告串成可执行的准备路径。
      </p>
      <div class="join__stats">
        <div class="join__stat">
          <p class="join__stat-value tabular-nums">1245</p>
          <p class="join__stat-label">条岗位样本</p>
        </div>
        <div class="join__stat">
          <p class="join__stat-value tabular-nums">20</p>
          <p class="join__stat-label">篇学习文档</p>
        </div>
      </div>
    </section>

    <section class="join__section">
      <h2 class="text-title-2 join__heading">我们在找谁</h2>
      <div class="join__roles">
        <article v-for="role in ROLE_CARDS" :key="role.title" class="join__role">
          <h3 class="join__role-title">{{ role.title }}</h3>
          <div class="join__role-item">
            <span class="join__role-label">做什么</span>
            <span class="join__role-text">{{ role.do }}</span>
          </div>
          <div class="join__role-item">
            <span class="join__role-label">要什么</span>
            <span class="join__role-text">{{ role.need }}</span>
          </div>
          <div class="join__role-item">
            <span class="join__role-label">每周投入</span>
            <span class="join__role-text">{{ role.hours }}</span>
          </div>
        </article>
      </div>
    </section>

    <section class="join__section">
      <h2 class="text-title-2 join__heading">合作方式</h2>
      <div class="join__partnerships">
        <div v-for="item in PARTNERSHIPS" :key="item.title" class="join__partnership">
          <p class="join__partnership-title">{{ item.title }}</p>
          <p class="join__partnership-desc">{{ item.description }}</p>
        </div>
      </div>
    </section>

    <section class="join__section">
      <h2 class="text-title-2 join__heading">我们能提供什么</h2>
      <ul class="join__list">
        <li>真实上线项目经历：参与从需求、开发到公测的完整链路。</li>
        <li>署名：页面、仓库与成果材料中保留你的贡献署名。</li>
        <li>可写进简历的产出：可量化的任务、上线结果与复盘记录。</li>
      </ul>
      <p class="join__no-pay">
        不承诺报酬：当前为学生团队作品，没有薪资或分成，参与前请确认时间投入。
      </p>
    </section>

    <section id="join-apply" ref="applySection" class="surface-card join__apply">
      <h2 class="text-title-2 join__heading">申请加入</h2>
      <p class="join__apply-lead">填写后我们会在 3 个工作日内通过你留下的联系方式回复。</p>

      <div v-if="submitted" class="join__receipt" role="status">
        <p class="join__receipt-title">已收到，3 个工作日内回复。</p>
        <p v-if="receiptId" class="join__receipt-desc">回执编号：{{ receiptId }}</p>
        <p v-else class="join__receipt-desc">我们已记录你的申请，无需重复提交。</p>
        <el-button round @click="handleReset">再提交一份</el-button>
      </div>

      <el-form
        v-else
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="join__form"
        @submit.prevent="handleSubmit"
      >
        <div class="form-row">
          <el-form-item label="姓名" prop="name" required>
            <el-input v-model="form.name" placeholder="2–20 个字符" :maxlength="20" />
          </el-form-item>
          <el-form-item label="学号或院系" prop="identity" required>
            <el-input
              v-model="form.identity"
              placeholder="如 2025111191 或 统计与信息学院"
              :maxlength="40"
            />
          </el-form-item>
        </div>

        <el-form-item label="意向角色（可多选）" prop="roles" required>
          <el-checkbox-group v-model="form.roles">
            <el-checkbox v-for="role in ROLE_OPTIONS" :key="role" :value="role">{{
              role
            }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>

        <el-form-item label="技能与经历" prop="skills" required>
          <el-input
            v-model="form.skills"
            type="textarea"
            :rows="4"
            resize="none"
            :maxlength="200"
            show-word-limit
            placeholder="写能验证的具体经历：做过的项目、用过的技术栈、负责的部分（10–200 字）"
          />
        </el-form-item>

        <div class="form-row">
          <el-form-item label="每周可投入" prop="weeklyHours" required>
            <el-radio-group v-model="form.weeklyHours">
              <el-radio v-for="option in WEEKLY_OPTIONS" :key="option" :value="option">
                {{ option }}
              </el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="联系方式" prop="contact" required>
            <el-input v-model="form.contact" placeholder="微信或邮箱" :maxlength="60" />
          </el-form-item>
        </div>

        <el-form-item label="作品链接（选填）" prop="portfolioUrl">
          <el-input
            v-model="form.portfolioUrl"
            placeholder="GitHub / 作品页 / 文档链接，以 http(s):// 开头"
            :maxlength="300"
          />
        </el-form-item>

        <el-form-item label="补充说明（选填）" prop="note">
          <el-input
            v-model="form.note"
            type="textarea"
            :rows="3"
            resize="none"
            :maxlength="300"
            show-word-limit
            placeholder="可写能投入的时间段、期望参与的方向等（300 字内）"
          />
        </el-form-item>

        <p v-if="errorMessage" class="join__error" role="alert">{{ errorMessage }}</p>

        <div class="join__actions">
          <el-button type="primary" round native-type="submit" :loading="submitting">
            提交申请
          </el-button>
          <span class="join__actions-hint">提交即表示同意我们通过联系方式与你沟通。</span>
        </div>
      </el-form>
    </section>

    <p class="join__footer">通讯邮箱: 279570740@qq.com</p>
  </div>
</template>

<script setup>
/**
 * 加入我们 · 团队招募与合作
 * -------------------------------------------------
 * 性质依据：路由 `/join-us` 位于导航「账户」分组（个人中心旁），`requiresAuth: false`
 * 允许访客查看；原页面只留有编辑式骨架与「正文待补充」。产品当前处于公测，
 * 页面需要的是招募协作成员与合作方，而不是公测报名（报名入口是独立 `/register`）。
 *
 * 申请接口已按后端 `POST /team/applications` 对接，统一走 `api/joinUs.js`
 * 适配层（可用 VITE_JOIN_US_APPLICATION_PATH 覆盖）。
 */
import { reactive, ref } from 'vue'

import PageTitle from '@/components/common/PageTitle.vue'
import { describeJoinApplicationError, submitJoinApplication } from '@/api/joinUs'

const ROLE_CARDS = [
  {
    title: '前端',
    do: 'Vue 3 业务页面与交互实现，覆盖加载、空态与错误态。',
    need: '熟悉 Vue 3 Composition API 与 Vue Router；能用现有 CSS 令牌还原界面；会看控制台定位问题。',
    hours: '每周 5–10 小时',
  },
  {
    title: '后端',
    do: 'FastAPI 接口、数据模型与权限校验，对接岗位数据与 AI 任务链路。',
    need: '能写 Python + FastAPI；熟悉 SQL 与异步查询；看得懂接口文档并补测试。',
    hours: '每周 5–10 小时',
  },
  {
    title: '数据',
    do: '岗位数据清洗、去重与统计口径维护，产出看板与报告所需的聚合数据。',
    need: '会 SQL 与 Python（pandas）；能核对样本量与覆盖率；愿意把数据口径写清楚。',
    hours: '每周 5–10 小时',
  },
  {
    title: '设计',
    do: '界面结构、视觉规范与移动端适配，维护组件与设计令牌的一致性。',
    need: '会用 Figma；理解间距、字号、圆角的令牌体系；能输出可落地的页面标注。',
    hours: '每周 5 小时以内',
  },
  {
    title: '运营',
    do: '公测推广、用户访谈与反馈整理，把反馈拆成可执行的需求。',
    need: '能独立写推广文案并维护社群；会做访谈记录与问题归类；每周能跟一次进度。',
    hours: '每周 5–10 小时',
  },
]

const ROLE_OPTIONS = ['前端', '后端', '数据', '设计', '运营', '合作']
const WEEKLY_OPTIONS = ['5 小时以内', '5–10 小时', '10 小时以上']
const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const PARTNERSHIPS = [
  {
    title: '院系课程 / 毕设合作',
    description: '把 OfferPilot 作为课程项目或毕业设计课题，我们提供数据、场景与工程支持。',
  },
  {
    title: '社团共建',
    description: '与求职、技术类社团联合办公测活动、工作坊与经验分享。',
  },
  {
    title: '数据与研究合作',
    description: '围绕岗位样本、技能缺口与学习路径做联合分析，成果可共同署名。',
  },
]

const formRef = ref(null)
const applySection = ref(null)
const submitting = ref(false)
const submitted = ref(false)
const errorMessage = ref('')
const receiptId = ref('')

const form = reactive({
  name: '',
  identity: '',
  roles: [],
  skills: '',
  weeklyHours: '',
  contact: '',
  portfolioUrl: '',
  note: '',
})

function validateName(_rule, value, callback) {
  const text = String(value || '').trim()
  if (text.length < 2 || text.length > 20) {
    callback(new Error('姓名需为 2–20 个字符'))
    return
  }
  callback()
}

function validateContact(_rule, value, callback) {
  const text = String(value || '').trim()
  if (text.length < 3 || text.length > 60) {
    callback(new Error('请填写有效的微信或邮箱（3–60 个字符）'))
    return
  }
  if (text.includes('@') && !EMAIL_REGEX.test(text)) {
    callback(new Error('邮箱格式不正确，请核对后填写'))
    return
  }
  callback()
}

function validatePortfolio(_rule, value, callback) {
  const text = String(value || '').trim()
  if (text && !/^https?:\/\/\S+$/i.test(text)) {
    callback(new Error('作品链接需以 http:// 或 https:// 开头'))
    return
  }
  callback()
}

function validateSkills(_rule, value, callback) {
  const text = String(value || '').trim()
  if (text.length < 10 || text.length > 200) {
    callback(new Error('技能与经历需为 10–200 个字符'))
    return
  }
  callback()
}

const rules = {
  name: [{ validator: validateName, trigger: 'blur' }],
  identity: [
    { required: true, message: '请填写学号或院系', trigger: 'blur' },
    { max: 40, message: '学号或院系最多 40 个字符', trigger: 'blur' },
  ],
  roles: [
    { type: 'array', required: true, min: 1, message: '请选择至少一个意向角色', trigger: 'change' },
  ],
  skills: [{ validator: validateSkills, trigger: 'blur' }],
  weeklyHours: [{ required: true, message: '请选择每周可投入时间', trigger: 'change' }],
  contact: [{ validator: validateContact, trigger: 'blur' }],
  portfolioUrl: [{ validator: validatePortfolio, trigger: 'blur' }],
}

function scrollToApply() {
  applySection.value?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
}

async function handleSubmit() {
  if (submitting.value) return
  errorMessage.value = ''

  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    const receipt = await submitJoinApplication(form)
    receiptId.value = receipt.id
    submitted.value = true
  } catch (error) {
    errorMessage.value = describeJoinApplicationError(error)
  } finally {
    submitting.value = false
  }
}

function handleReset() {
  Object.assign(form, {
    name: '',
    identity: '',
    roles: [],
    skills: '',
    weeklyHours: '',
    contact: '',
    portfolioUrl: '',
    note: '',
  })
  errorMessage.value = ''
  receiptId.value = ''
  submitted.value = false
  formRef.value?.clearValidate?.()
}
</script>

<style scoped>
.join {
  gap: var(--space-8);
  padding-top: var(--space-8);
  padding-bottom: var(--space-9);
}

.join__hero-note {
  margin-top: calc(var(--space-3) * -1);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.join__section {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  max-width: 860px;
}

.join__heading {
  color: var(--color-label);
}

.join__body {
  font-size: 17px;
  line-height: 28px;
  color: var(--color-label-secondary);
}

.join__stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
  max-width: 460px;
  margin-top: var(--space-2);
}

.join__stat {
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.join__stat-value {
  font-size: 28px;
  line-height: 34px;
  font-weight: 600;
  color: var(--color-label);
}

.join__stat-label {
  margin-top: 2px;
  font-size: 13px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.join__roles {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: var(--space-3);
  margin-top: var(--space-2);
}

.join__role {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  border-radius: var(--radius-card);
  background-color: var(--color-surface);
  box-shadow: var(--shadow-1);
}

.join__role-title {
  font-size: 17px;
  line-height: 22px;
  font-weight: 600;
  color: var(--color-label);
}

.join__role-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.join__role-label {
  font-size: 12px;
  line-height: 16px;
  color: var(--color-label-tertiary);
}

.join__role-text {
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.join__partnerships {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin-top: var(--space-2);
}

.join__partnership {
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
}

.join__partnership-title {
  font-size: 15px;
  line-height: 21px;
  font-weight: 600;
  color: var(--color-label);
}

.join__partnership-desc {
  margin-top: 2px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.join__list {
  display: grid;
  gap: var(--space-2);
  margin: 0;
  padding-left: 1.2em;
  font-size: 17px;
  line-height: 28px;
  color: var(--color-label-secondary);
}

.join__no-pay {
  margin-top: var(--space-1);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-control);
  background-color: var(--color-fill-secondary);
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.join__apply {
  max-width: 760px;
  padding: var(--space-5);
}

.join__apply-lead {
  margin-top: var(--space-2);
  font-size: 14px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.join__form {
  margin-top: var(--space-4);
}

.join__receipt {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--space-2);
  margin-top: var(--space-4);
  padding: var(--space-4);
  border-radius: var(--radius-control);
  background-color: color-mix(in srgb, var(--color-accent) 8%, transparent);
}

.join__receipt-title {
  font-size: 17px;
  line-height: 24px;
  font-weight: 600;
  color: var(--color-accent);
}

.join__receipt-desc {
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-secondary);
}

.join__error {
  margin: var(--space-1) 0 var(--space-2);
  font-size: 13px;
  line-height: 18px;
  color: var(--color-danger);
}

.join__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
  margin-top: var(--space-2);
}

.join__actions-hint {
  font-size: 12px;
  line-height: 18px;
  color: var(--color-label-tertiary);
}

.join__footer {
  max-width: 860px;
  font-size: 13px;
  line-height: 20px;
  color: var(--color-label-tertiary);
}

@media (max-width: 767px) {
  .join {
    gap: var(--space-6);
    padding-top: var(--space-5);
  }

  .join__stat-value {
    font-size: 24px;
    line-height: 30px;
  }

  .join__body,
  .join__list {
    font-size: 16px;
    line-height: 26px;
  }

  .join__apply {
    padding: var(--space-4);
  }

  .join__actions-hint {
    width: 100%;
  }
}
</style>
