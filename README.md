# OfferPilot

OfferPilot 是面向高校毕业生的一站式求职辅助平台。项目把岗位市场数据、求职报告、简历排版、学习规划、交流社区与 AI 助手整合在一个站点内，支持本地开发与 Docker Compose 私有化部署。所有用户数据与生成产物都保存在自己的服务器上，不依赖外部云服务。

## 主要功能

| 模块 | 说明 | 是否需要 AI |
|---|---|---|
| 账号认证 | 手机号验证码注册、手机号 + 密码登录、JWT 令牌、登录失败锁定、修改密码 | 否 |
| 个人中心 | 个人画像（学校/专业/学历/城市/目标岗位）、教育经历、项目经历、技能、账号安全、AI 模型设置 | 否 |
| 数据仪表盘 | 岗位市场聚合统计、岗位技能画像、技术前沿动态 | 否 |
| 学习规划 | 按目标岗位生成知识点与周计划，浏览、导入学习资源库 | 可选 |
| 求职报告 | 生成岗位适配分析报告，导出 PDF | 可选 |
| 简历排版 | 在线编辑简历，导出 PDF 与 LaTeX 源文件（xelatex 编译） | 否 |
| 交流社区 | 发帖、评论、点赞、图片/文件附件，管理员内容审核 | 否 |
| 私信 | 用户间私信（MVP 采用轮询） | 否 |
| AI 助手 | 多轮问答、会话恢复 | 是（BYOK） |
| Agent 知识库 | 内置求职知识库命令查询 | 否 |
| 反馈 | 用户反馈（含 Bug 反馈）提交与处理进度查询 | 否 |
| 每日签到 | 签到领取简历生成额度 | 否 |
| 管理后台 | 资源管理、反馈管理、内容审核、管理员管理（管理员 / 超级管理员） | 否 |
| 更新日志 | 站内查看版本更新记录 | 否 |

AI 能力采用 BYOK（用户自带模型密钥）：项目不内置任何平台级模型密钥，未配置时相关功能返回可读提示，不影响认证、画像、简历、报告、学习规划、仪表盘、社区等基础功能。

## 技术栈

- **前端**：Vue 3.5 + Vite 8 + Element Plus 2.14 + Vue Router 5，测试使用 Vitest，静态检查使用 oxlint / Prettier
- **后端**：Python 3.13 + FastAPI + SQLAlchemy 2.x（异步）+ Alembic + Pydantic 2
- **AI 编排**：LangChain 1.x，模型调用统一走 OpenAI 兼容 HTTP 接口
- **数据库**：本地与私有化默认 SQLite（aiosqlite），生产可切换 MySQL 8.0（aiomysql）
- **文档生成**：xelatex + TeX Live + Noto CJK 字体，生成中文简历与报告 PDF
- **部署**：Docker Compose（backend + nginx），前端多阶段构建后由 nginx 托管并反代 `/api/v1`

## 目录结构

```text
OfferPilot/
├── backend/                 # FastAPI 后端
│   ├── app/                 # 应用源码（routers / services / models / schemas / core / db）
│   ├── ai/                  # AI 编排（BYOK、模型服务、检索、护栏、配额）
│   ├── alembic/             # 数据库迁移脚本
│   ├── scripts/             # 数据导入、备份、管理员授权等运维脚本
│   ├── data/                # 岗位样本、学习资源、技术前沿等种子数据
│   ├── tests/               # pytest 测试
│   └── docs/api/            # 接口约定与各资源 API 文档
├── frontend/                # Vue 3 前端
│   ├── src/views/           # 页面（首页、仪表盘、学习规划、社区、报告、简历、个人中心、管理后台等）
│   ├── src/api/             # 接口封装
│   ├── src/mocks/           # 开发模式 Mock 数据与场景
│   ├── src/components/      # 通用组件
│   └── src/router/          # 路由与守卫
├── deploy/                  # Docker Compose 私有化部署（Dockerfile / nginx / 环境变量模板）
├── docs/                    # 产品、数据与设计原型文档
├── patches/                 # 后端安全加固补丁及说明
├── Product_Manager/         # 协作提示词与前端/后端资源包
├── AGENT.md                 # AI 协作团队的通用规则
├── LICENSE                  # MIT 许可证
└── README.md
```

## 本地运行

### 环境要求

- Python 3.13+
- Node.js `^22.18.0 || >=24.12.0`
- 可选：xelatex（仅生成 PDF 简历/报告时需要）

### 后端

```bash
cd backend

# 1. 创建虚拟环境并安装依赖
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt

# 2. 准备环境变量（本地开发必须显式设置 APP_ENV=local）
cp .env.example .env

# 3. 初始化数据库（默认 SQLite：backend/app.db）
alembic upgrade head

# 4. 启动
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查：`http://127.0.0.1:8000/healthz`。

### 前端

```bash
cd frontend
npm install
npm run dev
```

开发服务器默认使用 Mock 数据与演示账号（`13800000000` / `Demo@123456`），不依赖后端即可预览页面。需要联调真实后端时，在 `frontend/.env.local` 中设置：

```dotenv
VITE_USE_MOCK=false
```

Vite 会把 `/api/v1` 代理到 `http://127.0.0.1:8000`，可通过 `VITE_API_PROXY_TARGET` 覆盖。

### 测试与检查

```bash
# 后端
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check app tests

# 前端
cd frontend
npm run test:unit
npm run lint
```

## 私有化部署

`deploy/` 提供基于 Docker Compose 的一键部署方案，适合企业内网或自有服务器。完整的环境要求、备份恢复与常见问题见 [deploy/README.md](deploy/README.md)。

```bash
# 1. 准备配置
cp deploy/.env.example deploy/.env

# 2. 至少修改：JWT_SECRET、CORS_ALLOW_ORIGINS、ADMIN_BOOTSTRAP_PHONES
#    JWT_SECRET 可用：openssl rand -hex 32

# 3. 构建并启动
docker compose -f deploy/docker-compose.yml up -d --build
```

启动后访问 `http://<宿主机IP>:8080`。运行时数据（SQLite 数据库、PDF/tex 产物、日志）统一存放在 Docker 命名卷 `offerpilot-data` 中，删除容器不会丢数据。

## 开发者

仓库沿用按开发者命名的分支：`master` 为主干，个人分支包括 `LuXc`、`Sunhk`、`Ver.Wang`、`Lee`。

| 开发者 | 分支 | 主要方向 |
|---|---|---|
| Lucifer33-git | `LuXc` | 后端架构、认证鉴权、数据模型、私有化部署与版本发布 |
| ak777774 | `Sunhk` | 前端交互与个人中心、国际化、社区多模态附件、账号体验 |
| AndrewWang-404 | `Ver.Wang` | 个人资料与城市校验、社区点赞、学号年份校验 |
| it-remains-so-to-this-day | `Lee` | 反馈模块、私信已读状态、城市区域选择 |

## 参考与致谢

产品形态参考了 [MadsLorentzen/ai-job-search](https://github.com/MadsLorentzen/ai-job-search)（现规范地址
[ai-job-search-dev/ai-job-search](https://github.com/ai-job-search-dev/ai-job-search)，MIT License，
Copyright (c) 2026 Mads Lorentzen）的公开思路：求职流程的模块划分（岗位采集 / 匹配评分 / 报告 /
简历 / 学习规划）与上线前的事实一致性与可解析性校对清单。

**本项目未复制对方任何源代码**：技术栈（FastAPI + Vue 3 vs. Claude Code 命令 + Python 工具脚本）、
目录结构、数据来源与具体实现均为独立编写；仓库历史亦不含对方代码或其模板文件。因此不涉及
MIT 许可下的源码再分发，仅在此作思路来源说明。核对方法与结论见
[SKILL/REFERENCE-AUDIT.md](SKILL/REFERENCE-AUDIT.md)。

## 许可证

本项目采用 [MIT License](LICENSE) 开源，Copyright (c) 2026 OfferPilot。
