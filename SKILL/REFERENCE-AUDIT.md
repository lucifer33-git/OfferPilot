# 参考仓库同源核查记录

核查对象：[MadsLorentzen/ai-job-search](https://github.com/MadsLorentzen/ai-job-search)
（GitHub 已重定向到规范名 `ai-job-search-dev/ai-job-search`，默认分支 `master`，MIT License，
Copyright (c) 2026 Mads Lorentzen）。

## 结论

**没有代码复用，只参考了功能与流程思路。** OfferPilot 的源码、模板、测试与目录结构均为独立编写；
仓库全部历史提交中检索不到对方的代码、模板或工具文件。因此不构成 MIT 许可下的源码再分发，
不产生署名义务；README 的「参考与致谢」属于主动说明思路来源。

## 判断依据

### 1. 项目形态不同

| 维度 | ai-job-search | OfferPilot |
|---|---|---|
| 运行形态 | Claude Code 命令（`.claude/commands/*.md`）+ 技能说明（`.claude/skills/*/SKILL.md`） | FastAPI 服务 + Vue 3 前端 + SQLite/MySQL |
| 代码组织 | `tools/*.py` 单文件 CLI 工具（robots_check、fetch_page、posting_guard…） | 分层架构：`app/routers`、`app/services`、`app/models`、`alembic` |
| 数据 | 本地 `documents/` 目录 + CSV tracker + JSON 状态文件 | 关系库表（`jobs`、`reports`、`resume_tasks`、`tech_frontier_repos`…） |
| 岗位来源 | 用户自行复制的社区 portal CLI（Bun）+ WebSearch | 腾讯 / 京东公开校招 JSON 接口 + GitHub Search API |
| LaTeX | `moderncv` banking 样式，`lualatex` 编译 | `article` + `xeCJK`，`xelatex` 编译，模板由服务端按参数生成 |

### 2. 全量文件片段比对

方法：把两个仓库中所有 `.py / .md / .tex / .cls / .json / .yml / .toml / .js / .vue / .html / .css`
文件（跳过 `node_modules`、`.venv`、`build` 等）归一化为小写词元，取连续 6 词元做哈希，
计算任意两文件之间的片段覆盖率（交集 / 较小集合大小），阈值 8 个片段。

结果：**仅 1 对文件命中，覆盖率 1.3%**——`frontend/src/styles/base.css` 与
`tools/html_report.py` 共享 8 个片段，内容全部是通用的无障碍隐藏元素写法
（`position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: ...`），
属于行业通用 CSS 配方，不构成实现级重合。其余全部文件对覆盖率低于阈值。

### 3. 全历史关键标识检索

对 `git rev-list --all` 覆盖的每个提交执行 `git grep`，检索对方仓库的特征串：

| 检索串 | 命中 |
|---|---|
| `moderncv`、`\makecvtitle`、`moderncvstyle`、`fontawesome5` | 0（仅规划文档提到「参考 moderncv」的说明文字） |
| `Claude-User`（对方 robots 检查工具的 UA） | 0 |
| `posting_guard`、`robots_check`、`scrape_state`、`rank_state`、`job_key` | 0 |
| `provenance`（对方抓取溯源字段） | 0 |
| `Pip the courier`、`community-portals`（对方 README 专有名词） | 0 |

唯一命中仓库名的是历史规划文档 `docs/planning/前端页面布局与路由设计-v0.2.md`（后续版本已删除），
其中明确记录：「已核实 `MadsLorentzen/ai-job-search`…只沿用其功能结构」「视觉、布局、交互不再参考」
「不直接复制其视觉，只沿用『单栏、分区、页数限制、模板 manifest』的功能思路」。
这与代码现状一致：功能对齐，实现独立。

### 4. 关键实现逐一对照

| 能力 | ai-job-search 实现 | OfferPilot 实现 |
|---|---|---|
| robots.txt 判定 | 自研 RFC 9309 解析器（`tools/robots_check.py`，最长匹配、通配符贪心、DNS 固定） | 标准库 `urllib.robotparser` + 无效 robots 降级记录（`scripts/job_market/common.py`） |
| 页面抓取 | `curl` 子进程 + 地址固定 + 代理预筛（`tools/fetch_page.py`） | `requests.Session` + 退避重试（`scripts/job_market/common.py`） |
| 岗位采集 | 社区 portal CLI（Bun）+ 去重状态文件 | 腾讯 / 京东公开接口字段级解析与去重（`scripts/job_market/collect.py`） |
| 简历 | `moderncv` 模板 + 占位符替换 + 2 页限制 | 服务端生成 LaTeX（`article` + `xeCJK`），任务队列 + 额度 + PDF/.tex 产物 |
| 报告 | `/html-report` 离线 HTML 看板 | FastAPI 同步服务：数据快照、技能缺口、薪资洞察、AI 增强、PDF 导出 |
| 学习规划 | `upskill` 技能 Markdown 流程 | 后台生成任务 + 知识点结构校验 + 富文本渲染 |

## 处理结果

- 双方均为 MIT License，协议兼容；因无源码复用，`LICENSE` 无需追加第三方版权；
- 已在 [README.md](../README.md) 增加「参考与致谢」，写明思路来源、对方许可与「未复制源代码」；
- 未新增 `NOTICE` 文件，也未在源文件头添加对方版权声明——这与实际复用情况一致，避免虚假归属。

## 局限

本次核查针对**代码与模板同源**。产品命名、交互流程、文档表述层面的借鉴无法用文本比对完全排除；
可确认的是：没有任何对方源码、LaTeX 模板或工具脚本进入本仓库。
