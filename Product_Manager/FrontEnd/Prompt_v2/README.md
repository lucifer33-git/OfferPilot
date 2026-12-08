# FrontEnd 设计包 v2（另存版）

> 位置：`FrontEnd/Prompt_v2/`
> 旧版 `FrontEnd/BaseCss`、`FrontEnd/BaseDesign_Prompt`、`FrontEnd/HTML_Reference`、`FrontEnd/Material Library` **原样保留**，本目录不覆盖、不删除任何旧文件。
> 本目录是「入口 + 流程 + 分级规则 + 示例 + 自检」；旧目录继续作为素材库。

## 0. 30 秒上手

1. 让 Agent 先读 [`SKILL.md`](./SKILL.md)（只读这一页）。
2. 复制 [`prompts.md`](./prompts.md) 里的模板，明确说「使用 FrontEnd/Prompt_v2 设计包」。
3. 交付前跑 `node FrontEnd/Prompt_v2/scripts/check.mjs <文件>`，再按 [`checklists/self-check.md`](./checklists/self-check.md) 走查。

---

## 1. 为什么另存

旧包的问题不是内容差，而是**没有入口、没有触发条件、没有验收动作**：

- 风格、按钮、加载、Element Plus 分散在四个目录，Agent 不知道该先读哪个；
- 全是「参考参数」，没有「什么时候用 / 什么时候不要用」；
- 没有分级：改一个按钮和做一整页，读到的内容一样多；
- 没有自检：交付时只说「已遵循规范」，没有证据；
- 没有反例：模型知道「不要紫蓝渐变」，但会换成另一种模板。

v2 不重写素材，而是补上这五件事。

---

## 2. 三篇文章各抽了什么

| 文章 | 核心思路 | 落到本包 |
| --- | --- | --- |
| [5 个 Skill：演示审美和去 AI 味](https://mp.weixin.qq.com/s/LQHCIOxBd_tykfWzkTlBZQ) | 一个 Skill 只做一件事；先定媒介/风格/故事，再写代码；规则不够，要给 gold examples；用 film / 截图 / 测量做自检，而不是只读代码 | 三种模式（build / redesign / audit）；六步工作流；`references/examples.md` 正反例；`checklists/self-check.md` 渲染检查 |
| [一眼 AI 味的网页到底长什么样，Hallmark 列了 90 条罪状](https://mp.weixin.qq.com/s/jR7YCSzq6Eg2XxT3d9asuA) | 把「说不出的 AI 味」拆成可检查的 tell/fix；规则分 Floor / Reflex / Finish；先预检读项目、要真实素材；首屏单独做、冷审；最后跑多宽度检查 | `gates.md` 分级检查表；设计戳与豁免记录；首屏先做、冷审；`scripts/check.mjs` 静态检查 |
| [让 AI 做出好看又专业的 UI](https://mp.weixin.qq.com/s/ScRuYoHo6TMTpdbTZOwZCQ) | 先给 AI 看好设计；参考要具体到「借什么」；用现成组件而不是笼统「美化一下」；不复制品牌资产；列明开源组件与许可 | `references/examples.md` 的参考卡与 DESIGN.md 模板；`prompts.md` 模板 5；中文适配 |

> 说明：第一篇是视频文章，正文没有文字稿。本包依据其公开描述中的 5 个 Skill（Stageshow、anatomy、stack-diagram、unslop、ai-design-check）以及它们公开的规则来提炼，不假装读到了视频逐字稿。

---

## 3. 直接回答：「把提示词改成代码、包大一点才好用？」

结论：**一半成立，一半不成立。**

### 3.1 成立的部分

1. **规则要可判定，不能只写形容词。**
   「高级感」「现代简洁」无法执行；「正文 4.5:1 对比度」「15px 以下不许全大写加宽字距」「`transition` 不许写 `all`」可以执行。Hallmark 真正值钱的是把「一眼 AI」拆成 90 条 tell/fix，而不是它有多少主题。

2. **要有足够的例子和素材，而不是只有口号。**
   Stageshow 作者的原话大意是：只给规则，Agent 还是会把窗口缩成一张卡片；给它一个「窗口出血到画布外」的正例，它才会做对。所以包里必须有 gold examples、正反例、参考图借用点。

3. **可机器检查的部分，值得写成代码。**
   静态 CSS/模板检查、多宽度渲染、截图对比、对比度计算，这些用脚本做比让模型「读一遍代码」可靠。本包的 `scripts/check.mjs` 就是这一部分的最小实现。

4. **整页/整站任务，完整流程的收益很大。**
   Hallmark 官方展示里，同一提示词直出 26 个问题，走完流程后 0 个。流程（预检 → 首屏 → 分区 → 检查 → 冷审）本身比多写 50 条规则更有效。

### 3.2 不成立的部分

1. **包变大不会让 AI 更愿意用。**
   Hallmark 到 3.5 万星、6 万次安装，README 仍然写着「如果它没有自动触发，就直接点名：use hallmark to build ...」。触发靠的是**入口、描述、场景匹配和用户点名**，不是体积。把包从 100KB 加到 1MB，自动触发率不会因此上去。

2. **一次性塞进上下文的「大」，会伤害效果。**
   规则互相冲突、关键约束被截断、token 成本上升，模型反而更容易忘掉前面的硬规则。正确做法是**磁盘上可以大，入口必须薄**：先读一页 SKILL.md，再按任务只加载 1-3 个文件。

3. **「写成代码」不是必要条件。**
   审美判断、文案、版式取舍仍然要靠清单、例子和人工/冷审。代码化只解决「可验证」的子集；把全部规则写成代码既做不到，也会让包更难维护。

4. **过度规则会变成新的模板味。**
   Hallmark 作者自己承认：奶油纸底、胶囊按钮、近黑底荧光色，现在也「读起来像生成的」。规则是下限，不是审美保证；本包在 `gates.md` 末尾专门写了「规则也会过时」。

5. **触发率低通常不是包不够大，而是缺了这四样：**
   - 没有 `description` / 触发词，Agent 不知道什么时候该用；
   - 没有「任务类型 → 读哪个文件」的索引；
   - 没有强制流程，读完就忘；
   - 没有验收物，做没做无法判断。

### 3.3 一句话版本

> **不是「包越大越好」，而是「入口越薄、判据越硬、例子越具体、验收越可查」越好。**
> 代码化只做可判定的那一层；大包要靠分层加载，而不是一次性灌进上下文。

---

## 4. 目录结构

```text
FrontEnd/Prompt_v2/
├── README.md                      # 本文件：结论、结构、迁移说明
├── SKILL.md                       # Agent 入口：触发条件、模式、六步流程、输出契约
├── gates.md                       # 分级检查表：FLOOR / REFLEX / FINISH
├── prompts.md                     # 可直接复制的提示词（0-7）
├── references/
│   ├── style-index.md             # 23 套风格怎么选、风险、中文适配
│   ├── component-recipes.md       # 按钮、加载、空/错/禁用、表格页配方
│   └── examples.md                # 正反例、gold example、参考借用、DESIGN.md
├── checklists/
│   └── self-check.md              # 设计前评分、走查顺序、渲染矩阵、冷审、交付日志
└── scripts/
    └── check.mjs                  # 可选静态检查（Node 18+，无依赖）
```

### 加载顺序

1. 任何任务：先读 `SKILL.md`（只读这一页）。
2. 按 `SKILL.md` 第 6 节判断 L0-L3。
3. 只加载对应级别的文件。
4. 交付前读 `checklists/self-check.md`，跑脚本。

---

## 5. 怎么让 AI 真的用起来

### 5.1 最可靠：点名

```text
使用 FrontEnd/Prompt_v2 设计包，模式 build，任务规模 L2。
```

完整模板见 [`prompts.md`](./prompts.md)。模板 0 是「加载自检」：让 Agent 先复述规则，答不上来就是没加载。

### 5.2 次可靠：把入口放进 Agent 的规则文件

不同工具的位置不同：

| 工具 | 放哪里 |
| --- | --- |
| Claude Code | `.claude/skills/frontend-design-pack/SKILL.md` |
| Cursor | `.cursor/rules/frontend-design-pack.md` |
| Codex | 合并进 `AGENTS.md` |
| Trae / 其他 | 项目规则文件，或把 `SKILL.md` 作为附件 |

`SKILL.md` 已带 YAML frontmatter（`name` + `description`），`description` 里写了触发关键词。**不要**把整个 `gates.md` 塞进规则文件，只放入口。

如果只想在项目规则里加一句最小提示，可以放这段：

```markdown
## 前端设计

涉及 Vue3 / Element Plus 的页面、组件、样式、改版或 UI 审计时，先读
`FrontEnd/Prompt_v2/SKILL.md`，再按任务规模只加载需要的 references。
不要一次读完整个包；交付前必须给出规则走查表和设计戳。
```

### 5.3 不可靠：等它自动触发

即使在 Hallmark 这个体量，自动触发也不稳定。不要在这上面赌；重要任务直接点名。

---

## 6. 成本分级

| 级别 | 任务 | 读什么 | 是否冷审 | 是否跑脚本 |
| --- | --- | --- | --- | --- |
| L0 | 一个按钮/一个状态/一处间距 | `SKILL.md` + `component-recipes.md` | 否 | 可选 |
| L1 | 一个区块/一组卡片 | `SKILL.md` + `gates.md` 相关节 + `examples.md` | 建议 | 建议 |
| L2 | 新建一个页面 | 上述 + `style-index.md` + `self-check.md` | 是 | 是 |
| L3 | 全站改版/设计系统 | 全部 + 多宽度渲染 | 是，至少两轮 | 是 |

这就是对「包大一点」的正面回答：**包可以大，但要能按需切小。**

---

## 7. 与旧版的映射

| 旧版 | v2 里的位置 | 关系 |
| --- | --- | --- |
| `BaseCss/StylePrompt.md` | `references/style-index.md` | 抽成选型表；完整 23 套原文仍看旧文件 |
| `BaseCss/AppledesignCss.md` | `component-recipes.md` 的 token 与克制动效 | 保留原文；v2 只取可复用部分 |
| `BaseCss/BaseCss.txt` | `component-recipes.md` 的 token 示例 | 保留原文 |
| `BaseDesign_Prompt/ButtonDesign.md` | `component-recipes.md` §2 | 区分工具页/营销页；保留原文 |
| `BaseDesign_Prompt/LoadingDesign.md` | `component-recipes.md` §3-§4 | 保留原文 |
| `BaseDesign_Prompt/AI-Design-Skills/*` | `prompts.md`、`examples.md` 的参考驱动部分 | 保留原文；v2 补触发与流程 |
| `HTML_Reference/ElementPlus.md` | `component-recipes.md` 的 Element Plus 映射 | 保留原文 |
| `Material Library/*` | 不复制 | 使用前先看各自 README 的许可 |

---

## 8. 验证

### 8.1 静态检查

```powershell
node FrontEnd/Prompt_v2/scripts/check.mjs <文件或目录>
node FrontEnd/Prompt_v2/scripts/check.mjs <文件或目录> --json
```

只覆盖 FLOOR 中可静态判断的一部分：`transition: all`、动画宽高、`100vh/100vw`、紫蓝渐变、渐变字、纯黑纯白、缺 alt、autoplay 无 muted、占位人名等。**脚本通过 ≠ 设计通过。**

### 8.2 人工/冷审

按 `checklists/self-check.md` 走：

- 设计前 6 维评分；
- 9 类规则走查；
- 320 / 768 / 1280 / 1440 / 1920 渲染检查；
- 新会话冷审；
- 交付日志。

### 8.3 加载自检

用 `prompts.md` 模板 0，让 Agent 复述三种模式、三个级别、加载级别。答不上来就是没读。

---

## 9. 本版没有做什么

- **没有删除或覆盖旧文件**，旧包仍然是素材库。
- **没有引入第三方依赖**，脚本只用 Node 内置模块。
- **没有把 90 条英文落地页规则照搬**：那套规则主要针对英文营销页，中文后台工具的适配在 `gates.md` 的 T/Z 节。
- **没有承诺「自动触发」**：触发靠入口和点名；这是本版最重要的现实判断。
- **没有把规则当审美真理**：规则是下限；`gates.md` 末尾写了规则也会过时，需要定期回看。
