# OfferPilot 私有化部署

本目录提供 OfferPilot 的**容器化一键部署**方案（Docker Compose），适合在企业内网或自有服务器上私有化运行。所有数据留在本地，不依赖任何外部云服务。

> 本目录是面向私有化部署的精简容器化版本，按下列步骤即可完成部署。

---

## 一、环境要求

### 1.1 宿主机

| 项 | 最低配置 | 推荐配置 | 说明 |
|---|---|---|---|
| CPU | 2 核 | 2 核及以上 | 简历/报告 PDF 编译（xelatex）是 CPU 密集型 |
| 内存 | 4 GB | 4 GB 及以上 | **2 GB 会在编译 PDF 或构建前端时被 OOM 杀掉**，不建议 |
| 磁盘 | 40 GB | 60 GB+ | 镜像约 1.5–2 GB（含 TeX Live），PDF 产物与数据库持续累积 |
| 操作系统 | Linux（Ubuntu 22.04+ / Debian 12+） | 同左 | Windows / macOS 需 Docker Desktop |
| 对外端口 | 1 个 | — | 默认 `8080`，可在 `docker-compose.yml` 改 |

### 1.2 软件

- **Docker Engine 24.0+** 与 **Docker Compose v2**（`docker compose` 命令）
  - 验证：`docker compose version`
- 首次构建需能访问镜像源（`docker.io`）与 npm / pip 源；构建完成后运行可离线
- （可选）若要启用 AI 功能，需有可访问的大模型网关地址

### 1.3 网络

- 浏览器访问地址即 `CORS_ALLOW_ORIGINS` 的值，**必须与浏览器地址栏完全一致**（协议、域名/IP、端口都不能差）。
- 如需 HTTPS：在 nginx 前面再加一层反向代理（如 Traefik / 自建 nginx + certbot），或把 `docker-compose.yml` 的端口映射改成 `443:80` 并自行挂载证书。本方案默认 HTTP。

---

## 二、功能模块说明

OfferPilot 是面向求职者的一站式求职辅助平台，私有化部署后可用的功能模块如下：

| 模块 | 说明 | 是否需要 AI |
|---|---|---|
| **账号认证** | 手机号验证码注册 + 手机号密码登录；JWT 令牌；登录失败锁定 | 否 |
| **个人中心** | 个人画像（学校/专业/学历/城市/目标岗位）、教育经历、项目经历、技能维护、账号安全、AI 模型设置 | 否 |
| **数据仪表盘** | 岗位市场聚合统计、岗位技能画像、技术前沿动态（GitHub 公开仓库） | 否 |
| **学习规划** | 根据目标岗位生成学习计划（知识点 + 周计划）、学习资源库浏览与导入 | 规则版（可选 AI） |
| **求职报告** | 生成岗位适配分析报告，导出 PDF | 规则版（可选 AI） |
| **简历排版** | 在线编辑简历，生成 PDF 与 LaTeX 源文件（xelatex 编译） | 否 |
| **交流社区** | 发帖、评论、点赞；内容审核（管理员） | 否 |
| **私信** | 用户间私信（MVP 轮询，非 WebSocket） | 否 |
| **AI 助手** | 智能问答对话 | **是**（需配置模型） |
| **Agent 知识库** | 内置求职知识库命令查询 | 否 |
| **反馈** | 用户反馈提交与查询 | 否 |
| **管理后台** | 资源管理、反馈管理、内容审核、管理员管理（管理员 / 超级管理员） | 否 |

> 不带 AI 的核心功能（认证、画像、简历、报告、学习规划、仪表盘、社区）在私有化部署后**开箱即用**，无需任何模型配置。AI 助手与 AI 增强的报告/规划需用户自行配置模型密钥（BYOK）。

---

## 三、部署步骤

### 3.1 准备配置

```bash
# 在项目根目录执行
cp deploy/.env.example deploy/.env
```

编辑 `deploy/.env`，**至少修改以下三项**：

1. `JWT_SECRET` —— 替换为 32 位以上随机字符串：
   ```bash
   openssl rand -hex 32
   ```
2. `CORS_ALLOW_ORIGINS` —— 改成用户实际访问地址，例如：
   ```
   CORS_ALLOW_ORIGINS=http://192.168.1.10:8080
   ```
3. `ADMIN_BOOTSTRAP_PHONES` —— 填写首个管理员的手机号（需先注册），例如：
   ```
   ADMIN_BOOTSTRAP_PHONES=13800000000:SUPER_ADMIN
   ```

其余项使用默认值即可。详见 `.env.example` 内的中文注释。

### 3.2 构建并启动

```bash
docker compose -f deploy/docker-compose.yml up -d --build
```

首次构建较慢（安装 TeX Live + 中文字体约 5–15 分钟，取决于网速）。构建完成后自动启动。

### 3.3 验证

```bash
# 1) 容器状态：两个都应为 Up（healthy）
docker compose -f deploy/docker-compose.yml ps

# 2) 后端健康检查
curl -fsS http://127.0.0.1:8080/healthz
# 期望返回：{"code":0,"data":{"status":"ok",...,"version":"0.1.0"}}

# 3) 前端页面
# 浏览器打开 http://<宿主机IP>:8080 ，应看到 OfferPilot 登录页
```

### 3.4 首次登录

1. 用管理员手机号注册（`deploy/.env` 中 `ADMIN_BOOTSTRAP_PHONES` 指定的手机号会自动获得管理员角色，需先注册）。
2. 或注册后手动授权：
   ```bash
   docker compose -f deploy/docker-compose.yml exec backend \
     python scripts/grant_admin.py --phone <你的手机号>
   ```

---

## 四、数据持久化与备份

### 4.1 数据位置

所有运行时数据集中在 Docker 命名卷 `offerpilot-data`，挂载到后端容器的 `/data`：

| 内容 | 容器内路径 | 说明 |
|---|---|---|
| 数据库 | `/data/app.db` | SQLite 单文件（含 WAL/SHM） |
| PDF / tex 产物 | `/data/storage/` | 生成的简历、报告 |
| 应用日志 | `/data/logs/` | `app.log`，自动轮转 10MB × 5 |

**删除容器不会丢数据**；只有 `docker volume rm offerpilot-data` 才会清空。

### 4.2 备份

```bash
# 手动备份一次（导出到宿主机当前目录）
docker compose -f deploy/docker-compose.yml exec backend \
  python scripts/backup_db.py --output /data
# 备份包生成在容器 /data 下，复制出来：
docker cp offerpilot-backend:/data/offerpilot-backup-$(date +%Y%m%d).zip ./
```

或直接备份整个卷：
```bash
docker run --rm -v offerpilot-data:/data -v $(pwd):/backup alpine \
  tar czf /backup/offerpilot-data-$(date +%Y%m%d).tar.gz -C /data .
```

建议配置定时任务（cron）每天备份。

### 4.3 恢复

```bash
# 停服务
docker compose -f deploy/docker-compose.yml down
# 清空卷（先备份！）
docker volume rm offerpilot-data
# 重新创建并启动（entrypoint 会自动重建表结构）
docker compose -f deploy/docker-compose.yml up -d
# 再从备份 zip 恢复 app.db 与 storage/ 到卷内
```

---

## 五、日常运维

| 操作 | 命令 |
|---|---|
| 查看状态 | `docker compose -f deploy/docker-compose.yml ps` |
| 查看日志 | `docker compose -f deploy/docker-compose.yml logs -f backend` |
| 重启 | `docker compose -f deploy/docker-compose.yml restart` |
| 停止 | `docker compose -f deploy/docker-compose.yml down`（保留数据卷） |
| 更新代码后重建 | `git pull` → `docker compose -f deploy/docker-compose.yml up -d --build` |
| 改配置 | 编辑 `deploy/.env` → `docker compose -f deploy/docker-compose.yml up -d` |

---

## 六、从 SQLite 切换到 MySQL（可选）

私有化用户量较大时建议切换 MySQL：

1. 在 `docker-compose.yml` 增加 `mysql` 服务（MySQL 8.0），或使用外部 MySQL。
2. 修改 `deploy/.env`：
   ```
   DATABASE_URL=mysql+aiomysql://用户名:密码@mysql:3306/offerpilot?charset=utf8mb4
   # 去掉 ALLOW_SQLITE_IN_PRODUCTION 或设为 false
   ```
3. 重建：`docker compose -f deploy/docker-compose.yml up -d --build`。entrypoint 的 `alembic upgrade head` 会自动建表。

---

## 七、常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 后端容器启动失败，日志 `生产环境禁止使用 SQLite` | `.env` 未设 `ALLOW_SQLITE_IN_PRODUCTION=true` | 补上该项后重启 |
| 后端启动失败，日志 `必须配置 CORS_ALLOW_ORIGINS` | 该项为空 | 填实际访问地址，重启 |
| 后端启动失败，日志 `检测到 N 个 worker` | 环境里残留 `WEB_CONCURRENCY>1` | compose 已强制设为 1；若自建启动命令，确保 `--workers 1` |
| 浏览器能开页面但接口报跨域 | `CORS_ALLOW_ORIGINS` 与地址栏不一致 | 核对协议/域名/端口，完全一致后重启 |
| 所有用户触发限流 429 | `TRUSTED_PROXY_IPS` 未设或不等于 nginx 固定 IP | 设为 `172.28.0.10`（或 compose 里 nginx 的实际固定 IP），重启 |
| 简历/报告生成失败，中文是方块 | 中文字体未就绪 | 镜像已装；确认 `.env` 的 `LATEX_CJK_FONT_NAME=Noto Serif CJK SC`、`LATEX_CJK_FONT_PATH=` 留空 |
| PDF 生成报超时 | 机器性能不足或并发过高 | 调大 `LATEX_COMPILE_TIMEOUT_SECONDS` 与 nginx `proxy_read_timeout`；降低 `RESUME_COMPILE_MAX_CONCURRENCY` |
| 首次构建很慢 / 卡住 | 下载 TeX Live 包 | 正常，约 5–15 分钟；确认网络畅通 |

---

## 八、目录结构

```
deploy/
├── README.md              # 本文件：环境/功能说明 + 部署步骤
├── .env.example           # 环境变量模板（复制为 .env 后修改）
├── docker-compose.yml     # 一键编排：backend + nginx
├── backend.Dockerfile     # 后端镜像（Python + LaTeX + 中文字体）
├── frontend.Dockerfile    # 前端镜像（多阶段：Node 构建 → nginx 托管）
├── nginx/
│   └── nginx.conf         # nginx 站点配置（托管前端 + 反代 API）
└── scripts/
    └── entrypoint.sh      # 后端启动入口（迁移 → 导入数据 → 启动）
```
