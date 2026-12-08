# AI Design Skills 使用说明

> 来源：微信公众号文章 <https://mp.weixin.qq.com/s/GGn2DCc40UE344xr6JE2pw> 提到的设计师 Elaya 公开设计 Skill。
> 两个仓库均为 MIT 协议、纯 Markdown 规则文件；本目录只保留文档，Skill 源码需按第 1 节获取。

## 1. 资源概况与获取

| 仓库 | 内容 | Star | 大小 | 参考提交 |
| --- | --- | ---: | ---: | --- |
| [elayadesign/ai-design-skills](https://github.com/elayadesign/ai-design-skills) | `landing-page-design`、`figma-designer` | 约 16.5k | 158 KB | `456d9e0`（2026-11-02） |
| [elayadesign/redesign-skill](https://github.com/elayadesign/redesign-skill) | `redesign-existing-projects` | 约 563 | 19 KB | `7df13f6`（2026-10-26） |

### 获取资源包

本目录只保留使用文档，不包含 Skill 源码。按需克隆到任意目录（下称 `<资源包目录>`）：

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\resource-packs" | Out-Null
git clone --depth 1 https://github.com/elayadesign/ai-design-skills.git "$env:USERPROFILE\resource-packs\ai-design-skills"
git clone --depth 1 https://github.com/elayadesign/redesign-skill.git "$env:USERPROFILE\resource-packs\redesign-skill"

# GitHub 直连不稳定时走镜像（与上面两条二选一）
git clone --depth 1 https://ghfast.top/https://github.com/elayadesign/ai-design-skills.git "$env:USERPROFILE\resource-packs\ai-design-skills"
git clone --depth 1 https://ghfast.top/https://github.com/elayadesign/redesign-skill.git "$env:USERPROFILE\resource-packs\redesign-skill"
```

也可以不克隆，直接用第 6 节的 `npx skills add` 安装；但那只得到安装后的 Skill 文件，不保留仓库 README 与完整示例。

克隆后的目录结构：

```text
<资源包目录>/
├── ai-design-skills/
│   ├── README.md
│   ├── assets/slopscan-banner.png
│   └── skills/
│       ├── landing-page-design/SKILL.md    # 新建落地页
│       └── figma-designer/SKILL.md         # 在 Figma 中做设计
└── redesign-skill/
    ├── README.md
    └── skills/redesign-existing-projects/SKILL.md   # 改版现有站点
```

## 2. 三个 Skill 怎么选

| Skill | 适用场景 | 不适用 |
| --- | --- | --- |
| `landing-page-design` | 从零做落地页/营销页/组件/原型，需要结构、文案与视觉系统 | 已有页面的渐进式改版（用 redesign） |
| `redesign-existing-projects` | 已有网站「能跑但不好看」，先诊断再局部修复 | 从零设计；不允许改动技术栈的项目 |
| `figma-designer` | 通过 Figma MCP 在 Figma 里建变量、文字样式、Auto Layout、组件 | 不接 Figma、只写前端代码的场景 |

两个核心 Skill 互补：新页面用 `landing-page-design`，旧页面用 `redesign-existing-projects`，后者在具体数值上会回退到前者的规则。

## 3. landing-page-design 的核心逻辑

它把「落地页」定义得很窄：**一个 Offer → 一类受众 → 一个主行动**。整份规则分为两部分：

### Part A：先决定说什么、怎么排

1. **Intake（一次性问清）**：主行动、Offer、转化定义、ICP、要解决的问题、三大异议、流量来源、已有素材与证明、品牌语气与约束。缺失信息可合理假设，但要用一行说明。
2. **页面结构**：首屏（标题、副标题、主 CTA、一个证明信号、主视觉）→ 中段（问题到方案、3-5 个收益、三步流程、社会证明）→ 底部（6-12 个 FAQ、风险逆转、与顶部一致的最终 CTA）。
3. **布局四选一**：经典 Hero + 分区、长文故事、极简转化页、对比页；要求说明选择理由。
4. **转化与文案**：信息与流量来源匹配；首屏只放一个 CTA；收益优先于功能；用具体数字替代「提效/赋能」；至少一个风险逆转（试用/退款/随时取消）。
5. **构建顺序**：Hero → Benefits → How it works → Proof → FAQ → Final CTA，**逐区块生成，禁止每次重做整页**。
6. **SEO/AEO**：投放页/限时活动 `noindex`；常青页给 title、meta、内链与问答式 FAQ。

### Part B：一套可执行的视觉系统

- **字体**：Geist / Manrope / Geist Mono / Poppins；禁用 Inter、Roboto、Arial、Open Sans、Helvetica；不用斜体、不用 900 超粗；全站一种主字体。
- **字号**：全部吸附到 Tailwind 默认档位，禁止 `19px`、`1.4rem` 这类随意值；文字必须使用命名样式（Heading / Title / Body / Button / Caption）。
- **间距**：只允许 0、2、4、8、12、16、24、32、40、48、64、80、96px 这套 token。
- **圆角**：只用 Tailwind 档位；嵌套时 `内圆角 = 外圆角 − 间隙`，差值需大于 2 才应用。
- **背景**：纯色，禁止渐变；唯一允许的渐变是首屏标题文字。深色背景只允许 6 个指定色值。
- **首屏**：标题与副标题最大宽度 680px，按语义断行；主标题使用指定文字渐变。
- **图标**：Phosphor / Solar / Iconamoon；禁用 Material Icons。
- **动效**：基准曲线 `cubic-bezier(0.22,1,0.36,1)`，位移动 `duration-500`、颜色/透明度 `duration-300`；滚动显现用 `IntersectionObserver`，禁止未节流的 scroll 监听；必须支持 `prefers-reduced-motion`。
- **内容真实感**：文案直接写成稿；人名、品牌名要像真实行业；**禁止编造价格、数据、客户评价**，缺失时用 `{{price}}` 这类显式占位符。
- **状态完整**：Hover、Active、Focus、Loading、Empty、Error 全都要有；禁止死链。
- **交付清单**：404、隐私政策/条款、表单校验、skip link、favicon、meta/OG、alt、语义化 HTML、390px 无横向溢出。
- **强制区块**：大字号 Tagline 逐词显现（减动效时直接显示全文）。

它的输出顺序被固定为：页面大纲 → 首屏文案 → 收益 → 流程 → FAQ → SEO/AEO → 布局建议，然后才写代码。

## 4. redesign-existing-projects 的核心逻辑

它不是重写，而是**诊断 → 报告 → 按优先级局部修复**：

1. **Scan**：识别框架、样式方案（Tailwind/CSS Modules/vanilla CSS）与现有模式。
2. **Diagnose**：按检查表列出所有「AI 味」问题、缺失状态与代码问题；**先报告，等用户确认**。
3. **Fix**：在现有技术栈内按顺序修复，不迁移框架、不破坏功能、不加未确认依赖。

修复优先级：

1. 换字体 → 2. 颜色与表面清理 → 3. Hover/Active/Focus 状态 → 4. 布局与间距 → 5. 动效 → 6. 替换模板化组件 → 7. Loading/Empty/Error → 8. 文案 → 9. 字号细节。

它检查的典型问题包括：三列等宽功能卡、紫蓝 AI 渐变、全居中布局、单边卡片边框、`100vh`、默认缓动、圆头像、Lucide/Material 图标、假数据与圆整数字、缺失 404/表单校验/alt 等。

## 5. figma-designer（附带）

面向 Figma MCP 的设计规则：先检查文件里已有的变量/文字样式/组件，再建 Foundations（spacing、radius、双层颜色变量、Light/Dark 模式、文字样式），全部绑定到变量，组件覆盖所有状态。它建立在官方 Figma skills（`figma-use`、`figma-generate-design`、`figma-generate-library`）之上，不能单独替代那些技能。

## 6. 安装与生效

三种方式（详见 [AI-Design-Skills-环境配置.md](./AI-Design-Skills-环境配置.md)）：

```powershell
# 方式 A：skills CLI（需要 Node.js）
npx skills add elayadesign/ai-design-skills
npx skills add elayadesign/redesign-skill --skill redesign-existing-projects

# 方式 B：使用克隆后的文件手动复制（推荐，不依赖 GitHub 连接）
# Claude Code: 复制 skills/<name>/ 到 .claude/skills/
# Cursor: 复制 SKILL.md 到 .cursor/rules/<name>.md
# Codex: 合并进 AGENTS.md
```

验证是否生效：让 Agent 复述三条硬规则（允许的字体、间距 token、嵌套圆角公式），答不上来就是没加载。

## 7. 怎么用（自然语言即可）

- 新建页面：*"用 landing-page-design 给 {{产品}} 做一个面向 {{受众}} 的落地页，主行动是 {{预约演示}}。先问我缺失信息，再一次给出大纲、首屏文案和布局建议，确认后逐区块实现。"*
- 改版旧页：*"用 redesign-existing-projects 审计这个页面，先只报告问题，不要改代码；我确认后再按修复优先级处理。"*
- Figma：*"用 figma-designer 在这个文件里搭 Foundations 和一个定价页组件。"*

更多模板见 [AI-Design-Skills-提示词模板.md](./AI-Design-Skills-提示词模板.md)。

## 8. 自定义：只改 Design Values

两个核心 Skill 都把具体值集中在文件末尾的 **Design Values** 小节（`landing-page-design` 在 B 部分、`redesign` 在文末）。换品牌时**只改这一节**：字体、色值、间距、圆角、图标集、缓动曲线。其余审计与生成逻辑会自动跟随。

做中文页面时注意：

- 不要只替换拉丁字体名，要明确中文回退字体（如 `"Geist", "Noto Sans SC", sans-serif`）并实际检查渲染。
- 重新检查行长（约 65 字符的上限对中文不适用，通常 30-40 字/行更舒适）与断行、标点挤压。
- 英文文案规则（如句首大写、连字符）不能机械套用到中文。

## 9. 取舍与边界（原文提醒）

- 这是一套**个人设计习惯**，不是审美真理；适合借鉴和调整，不适合无脑全量套用。
- 逐字显现、滚动动效等规则全站照搬会形成另一种模板感；`prefers-reduced-motion` 下应直接显示完整内容。
- 作品集视频不等于真实业务验证；客户数、评分、评价必须用真实材料，带小数点的假数字也不是证据。
- 文件是规则，不是保证；最终效果仍取决于素材、品牌判断与人工验收。
- MIT 协议，可自由使用、修改、商用，无需署名（保留原 LICENSE 即可）。

## 10. 与本项目结合

当前项目的前端在 `FrontEnd/`：

- 做产品官网/推广页/新功能落地页：先套 `landing-page-design`，产物限定在 `FrontEnd/` 内，不引入新框架。
- 现有页面「功能齐但观感一般」：用 `redesign-existing-projects` 先诊断，按优先级改字体、颜色、状态与间距，避免整页重写。
- 需要先看问题清单：直接用模板 3（只审计不改代码），把输出的问题表作为改造任务列表。
