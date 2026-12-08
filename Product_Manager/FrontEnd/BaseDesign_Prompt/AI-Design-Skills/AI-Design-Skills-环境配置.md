# 设计 Skill 的 Agent 环境配置

> 这两个设计仓库是纯 Markdown 规则，**不需要 Rust、Python 或构建工具**。唯一的环境问题是：让 Agent 在正确的路径读到 `SKILL.md`。
> 配套文档：[AI-Design-Skills-使用说明.md](./AI-Design-Skills-使用说明.md)、[AI-Design-Skills-提示词模板.md](./AI-Design-Skills-提示词模板.md)。

## 0. 获取资源包（先做）

本目录只保留文档，Skill 源码需先克隆到本地（下称 `$ResourceRoot`）：

```powershell
$ResourceRoot = "$env:USERPROFILE\resource-packs"
New-Item -ItemType Directory -Force $ResourceRoot | Out-Null
git clone --depth 1 https://github.com/elayadesign/ai-design-skills.git "$ResourceRoot\ai-design-skills"
git clone --depth 1 https://github.com/elayadesign/redesign-skill.git "$ResourceRoot\redesign-skill"

# GitHub 直连不稳定时改用镜像（与上面两条二选一）
git clone --depth 1 https://ghfast.top/https://github.com/elayadesign/ai-design-skills.git "$ResourceRoot\ai-design-skills"
git clone --depth 1 https://ghfast.top/https://github.com/elayadesign/redesign-skill.git "$ResourceRoot\redesign-skill"
```

不想克隆时，可直接用第 2 节的 `npx skills add` 安装。

## 1. Agent 兼容矩阵

| 工具 | 读取方式 | 手动放置位置 |
| --- | --- | --- |
| Claude Code | Skill 目录 / 插件 | `.claude/skills/<skill>/SKILL.md`（项目级）或 `%USERPROFILE%\.claude\skills\<skill>\`（用户级） |
| Cursor | 项目规则 | `.cursor/rules/<skill>.md`，或粘贴到 Settings → Rules for AI |
| Codex | 项目说明文件 | 合并进 `AGENTS.md` |
| Windsurf | 项目规则 | `.windsurfrules` |
| Cline | 项目规则 | `.clinerules` |
| 其他 Agent（含 Trae） | 项目规则/系统提示/附件 | 放入该工具的项目规则文件，或把 `SKILL.md` 作为上下文附件 |
| Claude.ai（网页版） | Project / 对话附件 | 上传 `SKILL.md` 到 Project，或附在对话里说 "follow this" |

官方 README 的表述是：适用于 Claude Code、Cursor、Codex、Windsurf，以及任何能读取 Markdown 规则文件的工具。

## 2. 方式 A：skills CLI（需要 Node.js）

```powershell
node -v
npm -v
```

```powershell
# 列出仓库里的 skill
npx skills add elayadesign/ai-design-skills --list

# 交互式选择要装哪些 skill、给哪些 Agent
npx skills add elayadesign/ai-design-skills

# 只装 landing-page-design
npx skills add elayadesign/ai-design-skills --skill landing-page-design

# 指定 Agent（可多次 -a）
npx skills add elayadesign/ai-design-skills -a claude-code -a cursor

# 用户级安装、跳过确认
npx skills add elayadesign/ai-design-skills -g -y

# 改版 Skill 同理
npx skills add elayadesign/redesign-skill --skill redesign-existing-projects

# 后续更新
npx skills update
```

默认安装位置：Claude Code 为 `.claude/skills/`，Cursor/Codex 等为 `.agents/skills/`（以 CLI 输出为准）。

## 3. 方式 B：手动安装（推荐，不依赖 GitHub 连接）

先执行第 0 节克隆，再把 `$ResourceRoot` 下的 Skill 复制到对应位置。

### 3.1 Claude Code（项目级）

```powershell
New-Item -ItemType Directory -Force .claude\skills | Out-Null
Copy-Item -Recurse $ResourceRoot\ai-design-skills\skills\landing-page-design .claude\skills\
Copy-Item -Recurse $ResourceRoot\ai-design-skills\skills\figma-designer .claude\skills\
Copy-Item -Recurse $ResourceRoot\redesign-skill\skills\redesign-existing-projects .claude\skills\
```

用户级（所有项目可用）：

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills" | Out-Null
Copy-Item -Recurse $ResourceRoot\ai-design-skills\skills\landing-page-design "$env:USERPROFILE\.claude\skills\"
```

### 3.2 Cursor

```powershell
New-Item -ItemType Directory -Force .cursor\rules | Out-Null
Copy-Item $ResourceRoot\ai-design-skills\skills\landing-page-design\SKILL.md .cursor\rules\landing-page-design.md
Copy-Item $ResourceRoot\ai-design-skills\skills\figma-designer\SKILL.md .cursor\rules\figma-designer.md
Copy-Item $ResourceRoot\redesign-skill\skills\redesign-existing-projects\SKILL.md .cursor\rules\redesign-existing-projects.md
```

也可把内容粘贴到 **Settings → Rules for AI**。

### 3.3 Codex（AGENTS.md）

```powershell
Add-Content AGENTS.md "`n`n<!-- landing-page-design -->`n"
Get-Content $ResourceRoot\ai-design-skills\skills\landing-page-design\SKILL.md -Raw | Add-Content AGENTS.md
```

若有多个 Skill，按同样方式追加，并在每段前加注释标题；不要覆盖文件原有内容。

### 3.4 Windsurf / Cline / 其他

```powershell
# Windsurf
Add-Content .windsurfrules "`n`n"
Get-Content $ResourceRoot\ai-design-skills\skills\landing-page-design\SKILL.md -Raw | Add-Content .windsurfrules

# Cline
Add-Content .clinerules "`n`n"
Get-Content $ResourceRoot\ai-design-skills\skills\landing-page-design\SKILL.md -Raw | Add-Content .clinerules
```

其他工具：把 `SKILL.md` 放进其项目规则文件，或作为系统提示的一部分。文件是 UTF-8 Markdown，无需转换。

### 3.5 Claude.ai（无终端）

下载或打开 `$ResourceRoot\ai-design-skills\skills\landing-page-design\SKILL.md`，上传到 Project 的知识库，或在对话中附加并说明 "follow this skill"。

## 4. 生效验证

安装后在项目里问 Agent：

```text
请复述你加载到的设计规则中的三项硬约束：允许的字体、间距 token 列表、嵌套圆角公式。
```

能准确答出 Geist/Manrope 等字体、0/2/4/8/12/16/24/32/40/48/64/80/96px 间距、`inner = outer − gap` 即加载成功。若答不出：

- 确认文件路径与大小写正确（Windows 不区分，但部分工具区分）；
- Cursor 确认规则文件位于 `.cursor/rules/` 且已启用；
- 对话中显式点名 Skill：`使用 landing-page-design 规则`。

## 5. 更新

```powershell
# 已有 skills CLI
npx skills update

# 本地仓库更新（GitHub 直连异常时用 mirror 远程）
$ResourceRoot = "$env:USERPROFILE\resource-packs"
git -C "$ResourceRoot\ai-design-skills" pull origin       # 官方
git -C "$ResourceRoot\ai-design-skills" pull mirror       # 当前网络可用
git -C "$ResourceRoot\redesign-skill" pull origin
git -C "$ResourceRoot\redesign-skill" pull mirror
```

更新后重新复制到 Agent 规则目录即可。

## 6. 常见问题

| 现象 | 处理 |
| --- | --- |
| `npx` 不存在 | 安装 Node.js LTS，重开终端；或直接用手动复制 |
| `npx skills add` 卡住/失败 | 当前网络访问 GitHub 不稳定，改用第 3 节本地复制；或配置代理后重试 |
| Skill 不被触发 | 在提示词里显式写 `使用 landing-page-design 规则`；确认规则文件已被工具加载 |
| 规则太长被截断 | 只安装当前需要的 Skill；把 `SKILL.md` 作为附件而不是塞进系统提示 |
| 与项目现有规范冲突 | 在提示词中声明优先级：项目规范 > Skill 规则；Skill 自身也写明用户显式要求优先 |
| 同时装了两个设计 Skill | 做新页面用 landing，改旧页面用 redesign；不要让两者同时主导同一任务 |
| 中文排版效果差 | 在 Design Values 中补中文回退字体，并按中文习惯调整行长与断行，见使用说明第 8 节 |
