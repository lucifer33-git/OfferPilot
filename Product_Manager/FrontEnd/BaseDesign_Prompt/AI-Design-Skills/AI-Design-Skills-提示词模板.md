# 设计 Skill 通用提示词模板

> 用途：让 Claude Code、Cursor、Codex、Trae 等任何 Agent 都能稳定触发并使用 `landing-page-design` / `redesign-existing-projects`，不依赖某个工具的私有写法。
> 配套：[AI-Design-Skills-使用说明.md](./AI-Design-Skills-使用说明.md)、[AI-Design-Skills-环境配置.md](./AI-Design-Skills-环境配置.md)。

## 使用方式

1. 先按 [AI-Design-Skills-环境配置.md](./AI-Design-Skills-环境配置.md) 获取源码并把 Skill 放到 Agent 能读取的位置；未安装时，也可直接把 `SKILL.md` 作为附件发给 Agent。
2. 复制模板，替换 `{{...}}`。
3. 一次只让 Agent 做一件事：先诊断、再确认、后实现，避免它一口气重做整页。

### 占位符

| 占位符 | 含义 | 示例 |
| --- | --- | --- |
| `{{PRODUCT}}` | 产品/服务 | AI 会议纪要工具 |
| `{{AUDIENCE}}` | 目标受众 | 10-50 人的远程团队 |
| `{{ACTION}}` | 唯一主行动 | 预约演示 / 免费试用 / 加入等待列表 |
| `{{TRAFFIC}}` | 流量来源 | 搜索引擎 / 信息流广告 / 邮件 |
| `{{PROOF}}` | 真实素材 | 客户 Logo、案例、可公开的数据 |
| `{{STACK}}` | 前端技术栈 | React + Tailwind v4 / Vue + vanilla CSS |
| `{{PAGE_PATH}}` | 待改页面路径 | `FrontEnd/src/pages/landing.tsx` |
| `{{STYLE}}` | 视觉方向 | 极简编辑风 / 暖色纪实 / 深色产品感 |
| `{{LANG}}` | 页面语言 | 中文 / 英文 |

### 通用约束（建议附在每个模板末尾）

```text
硬性约束：
- 先完整阅读对应的 SKILL.md，再开始任何设计或改代码；先说明你采用了哪些规则。
- 不改技术栈、不新增依赖、不重写整个项目；每次改动保持可审查。
- 先诊断/给方案，等我确认后再改代码；不要一次重做整页。
- 不编造价格、客户数、评分、评价和 Logo；缺失信息用 {{placeholder}} 占位并明确标注。
- 所有交互元素必须有 hover / active / focus / loading / empty / error 状态。
- 项目已有规范与 Skill 冲突时，以项目规范为准；我的明确要求优先于 Skill。
```

---

## 模板 0：规则加载自检（不改代码）

```text
请阅读并加载 landing-page-design 规则（文件：<资源包目录>/ai-design-skills/skills/landing-page-design/SKILL.md；已安装时用实际安装路径）。
不要写代码，先用 10 行以内回答：
1. 允许的字体与禁用字体；
2. 间距 token 的完整列表；
3. 嵌套圆角公式与生效条件；
4. 背景渐变的唯一例外；
5. 你对 {{PRODUCT}} 这类产品的落地页会选 A/B/C/D 哪种布局，为什么。

如果你没有读到文件，请直接说“未加载”，不要凭记忆编造。
```

---

## 模板 1：从零做完整落地页

```text
使用 landing-page-design 规则，为 {{PRODUCT}} 做一个面向 {{AUDIENCE}} 的落地页。
唯一主行动：{{ACTION}}；流量来源：{{TRAFFIC}}；视觉方向：{{STYLE}}；语言：{{LANG}}；技术栈：{{STACK}}。

第一阶段（不要写代码）：
1. 一次性列出你缺失的 Intake 信息（主行动、Offer、异议、证明素材、约束），能合理假设的写明假设；
2. 输出：页面大纲、首屏文案（标题/副标题/CTA/证明行）、3-5 条收益、三步流程、6-12 个 FAQ、SEO/AEO 建议、布局类型与理由。

第二阶段（我确认后）：
按 Hero → Benefits → How it works → Proof → FAQ → Final CTA 的顺序逐区块实现。
每完成一个区块就停下让我看，不要重做已完成区块，不要整页重新生成。

真实素材：{{PROOF}}。没有提供的数字和评价一律用占位符，禁止编造。
```

---

## 模板 2：只改一个区块

```text
使用 landing-page-design 规则，只重做 {{PAGE_PATH}} 的 {{SECTION}} 区块（例如 Hero / Benefits / Pricing / FAQ）。
上下文：产品 {{PRODUCT}}，受众 {{AUDIENCE}}，主行动 {{ACTION}}，现有技术栈 {{STACK}}。

要求：
1. 先指出当前区块违反了哪些规则（字号、间距、圆角、对比、CTA、状态等），列成清单；
2. 只给这个区块的新实现，保持页面其他部分不动；
3. 文案直接写成稿，不写 Lorem Ipsum，不用被禁的营销词；
4. 不要新增依赖，不要改全局设计系统，除非我明确同意。

输出：问题清单 → 修改方案 → 完整代码 diff。
```

---

## 模板 3：旧页面只诊断（最安全的第一步）

```text
使用 redesign-existing-projects 规则审计 {{PAGE_PATH}}，本阶段不要修改任何代码。

按以下维度输出问题表（问题、位置 file:line、违反的规则、严重程度）：
字体与字号、颜色与背景、间距与圆角、布局、交互状态、动效、文案、组件模式、图标与图片、代码质量、缺失的交付项（404/法务链接/表单校验/alt/meta）。

最后给出：
1. 按 Fix Priority 排序的修复清单；
2. 你建议先做的 3 项及理由；
3. 哪些问题需要我提供真实素材或做产品决策，不能由你补写。
```

---

## 模板 4：旧页面按优先级修复

```text
使用 redesign-existing-projects 规则修复 {{PAGE_PATH}}，技术栈 {{STACK}}。
先执行模板 3 的诊断并等我确认清单，然后严格按 Fix Priority 顺序修改：
字体 → 颜色/表面 → hover/active/focus → 布局/间距 → 动效 → 模板化组件 → loading/empty/error → 文案 → 字号细节。

规则：
- 保留现有功能与信息架构，不迁移框架、不重写页面；
- 每完成一个优先级就运行现有测试/构建，报告结果；
- 需要新依赖时先问我；
- Tailwind 项目先确认 v3 还是 v4 再改配置；
- 不能发明 Design Values 之外的值，缺口先问我。
```

---

## 模板 5：中文页面适配

```text
使用 landing-page-design 规则为 {{PRODUCT}} 设计中文落地页（{{AUDIENCE}}，主行动 {{ACTION}}）。

在 Skill 的 Design Values 基础上做中文适配：
1. 明确中文字体回退栈（例如 "Geist", "Noto Sans SC", sans-serif），不要只写拉丁字体；
2. 正文行长按中文习惯控制在约 30-40 字/行，重新检查断行与标点；
3. 英文的句首大写、连字符、字距规则不要机械套用到中文；
4. 视觉字号档位可沿用 Tailwind scale，但用中文样张实际验证标题不孤字、不挤行；
5. 保持一个主行动、一个主 CTA，避免中文营销套话（赋能、闭环、颠覆、极致）。

先给我排版方案与首屏中文文案，确认后再实现。
```

---

## 模板 6：替换成自己的品牌设计系统

```text
这份 Skill 的具体值集中在 Design Values 小节。请只修改该小节，把设计系统替换为我的品牌规范：
- 字体：{{FONTS}}
- 主色/强调色：{{COLORS}}
- 间距与圆角：{{SPACING_RADIUS}}
- 图标集：{{ICONS}}
- 动效曲线：{{MOTION}}

要求：
1. 先展示修改后的 Design Values 小节，不要改其他规则文字；
2. 检查审计/生成规则是否仍能引用这些值，列出冲突点；
3. 用一个现有页面/区块做试点，按新值输出修改建议，不动代码，等我确认。
```

---

## 模板 7：在 Figma 中设计

```text
使用 figma-designer 规则，在 Figma 文件 {{FIGMA_URL}} 中设计 {{DELIVERABLE}}（页面/组件/设计系统）。
产品 {{PRODUCT}}，受众 {{AUDIENCE}}，视觉方向 {{STYLE}}。

要求：
1. 先列出文件现有的变量集合、文字样式与组件，能复用就复用；
2. 缺少 Foundations 时先建 spacing/radius 变量、双层颜色变量（Light/Dark 模式）、文字样式，并放一个绑定变量的 Foundations frame；
3. 组件覆盖 hover/active/focus/disabled/loading/empty/error；
4. 不硬编码颜色和间距，全部绑定变量；
5. 每次修改前说明将创建/改动哪些节点。
```

---

## 模板 8：English universal prompt

```text
Use the `landing-page-design` skill (file: <resource-root>/ai-design-skills/skills/landing-page-design/SKILL.md, or its installed path) to build a landing page for {{PRODUCT}}.

Context:
- Audience: {{AUDIENCE}}
- Single primary action: {{ACTION}}
- Traffic source: {{TRAFFIC}}
- Stack: {{STACK}}
- Language: {{LANG}}

Work in two phases:
1. Intake in one batch, then return the page outline, hero copy, benefits, how-it-works, FAQ, SEO/AEO notes, and layout choice with reasoning. Do not write code yet.
2. After approval, implement section by section in this order: hero, benefits, how it works, proof, FAQ, final CTA. Never regenerate the whole page.

Rules: read the skill before designing; no invented prices, metrics, testimonials, or logos (use explicit placeholders); one primary CTA; every interactive element needs hover, active, focus, loading, empty, and error states; do not change the stack or add dependencies; report before fixing anything.
```

---

## 场景组合建议

| 诉求 | 用哪个模板 | 说明 |
| --- | --- | --- |
| 先确认 Skill 是否加载 | 0 | 只读，10 行验证 |
| 新落地页/营销页 | 1 | 两阶段，逐区块实现 |
| 只改首屏或某个区块 | 2 | 不动其他部分 |
| 旧页面问题不清楚 | 3 | 零风险，先拿问题清单 |
| 旧页面确定要改 | 4 | 严格按 Fix Priority |
| 中文站/中文落地页 | 5 | 字体、行长、文案本地化 |
| 换成公司品牌规范 | 6 | 只改 Design Values |
| Figma 里出稿 | 7 | 需要 Figma MCP |
| 跨工具通用 | 8 | 英文版，行为一致 |

### 填入本项目的示例

```text
使用 redesign-existing-projects 规则审计 FrontEnd/src/pages/landing.tsx，
技术栈 React + Tailwind v4，先只报告问题、不要改代码。
重点看：三列等宽功能卡、紫蓝渐变、缺失的 hover/focus/loading 状态、虚构的客户数字。
```

把这段直接发给 Agent，或替换模板 3 中的 `{{PAGE_PATH}}` 与 `{{STACK}}`。
