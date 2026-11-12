---
id: linux-basics
title: Linux 与运维部署基础
category: 计算机类
tags:
  - Linux
  - Shell
  - systemd
  - Nginx
  - Docker
  - 部署
  - 运维
audience:
  - 实习
  - 应届
  - 社招
level: BEGINNER
minutes: 80
status: PUBLISHED
sort_weight: 80
---

# Linux 与运维部署基础

## 这篇解决什么问题

服务在本地能跑，上线后却 502、端口不通、日志找不到。本文把 Linux 基础命令与最小部署流程连起来：文件与进程、端口与日志、systemd 托管、Nginx 反向代理、Docker 打包、健康检查与回滚。目标是你能在服务器上定位问题，而不是只会重启。

## 前置知识

- 会用命令行进入目录、查看文件。
- 了解 HTTP 请求与端口的基本概念。
- 有一个能运行的 Web 服务或静态站点。

## 知识点拆解

### 知识点 1：文件、权限与进程

**概念**：需要能说明并实际使用 `ls`、`cd`、`cp`、`mv`、`rm`、`find`、`grep`、`head`、`tail -f`；理解读写执行位与 `chmod`、`chown`；用 `ps aux`、`top`、`kill` 管理进程。

**为什么重要**：删除与覆盖前先确认路径，生产环境避免直接 `rm -rf`。

**易错点**：服务起不来就反复重启，不看退出码与日志。

**可执行练习**：在本地虚拟机或云主机部署一个 Web 服务，用 `ss` 与 `curl` 验证端口与响应。

### 知识点 2：网络与日志排查

**概念**：用 `ss -lntp` 或 `lsof -i :8000` 查端口监听；用 `curl -v` 看状态码、响应头与耗时；用 `ping`、`nc` 检查连通性。

**为什么重要**：日志用 `grep -n` 定位错误、用 `tail -f` 跟踪、用请求 ID 串联链路。排查顺序：进程在不在 → 端口通不通 → 请求到没到 → 日志报什么 → 资源是否耗尽。

**易错点**：直接改生产配置文件，没有备份与变更记录。

**可执行练习**：写一个 systemd unit，让服务开机自启，并模拟进程崩溃观察自动重启。

### 知识点 3：进程托管

**概念**：用 systemd 管理服务：写 unit 文件，配置 `ExecStart`、`Restart`、`WorkingDirectory`、环境变量与日志。

**为什么重要**：掌握 `systemctl start/status/logs`。服务崩溃时先看退出码与最近日志，不要盲目重启。```ini [Unit] Description=Learning API After=network.target [Service] WorkingDirectory=/opt/learning ExecStart=/opt/learning/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 Restart=on-failure EnvironmentFile=/opt/learning/.env [Install] WantedBy=multi-user.target ```

**易错点**：用 `nohup` 起服务却不做进程托管，机器重启后服务消失。

**可执行练习**：配置 Nginx 反向代理，把 80 端口转发到应用 8000，验证真实客户端 IP。

### 知识点 4：反向代理与容器

**概念**：Nginx 负责 TLS、静态资源与反向代理，把公网 443 转发到本机 8000。

**为什么重要**：配置 `proxy_set_header`，保证后端能拿到真实客户端 IP。Docker 把应用与依赖打包，理解镜像、容器、端口映射与卷；多阶段构建减小镜像体积。不要把密钥写进镜像。

**易错点**：Nginx 配了代理但没传真实 IP 与协议头，后端日志全是 127.0.0.1。

**可执行练习**：用 Dockerfile 打包应用，构建镜像并运行，比较镜像大小与启动时间。

### 知识点 5：发布与回滚

**概念**：发布前：构建产物、数据库迁移、环境变量检查、健康检查。

**为什么重要**：发布后：看启动日志、探测 `/health`、观察错误率与延迟。准备回滚：保留上一版镜像或构建产物，数据库迁移要可逆或向后兼容。变更记录写清版本、时间、影响范围。每次发布都按同一份清单执行，减少“这次情况特殊”带来的遗漏。

**易错点**：镜像里包含 `.env` 与密钥，推到公共仓库造成泄露。

**可执行练习**：写一份 10 行排障清单，覆盖进程、端口、日志、磁盘、内存五类问题。

## 可执行练习

1. 在本地虚拟机或云主机部署一个 Web 服务，用 `ss` 与 `curl` 验证端口与响应。
2. 写一个 systemd unit，让服务开机自启，并模拟进程崩溃观察自动重启。
3. 配置 Nginx 反向代理，把 80 端口转发到应用 8000，验证真实客户端 IP。
4. 用 Dockerfile 打包应用，构建镜像并运行，比较镜像大小与启动时间。
5. 写一份 10 行排障清单，覆盖进程、端口、日志、磁盘、内存五类问题。
6. 模拟一次失败发布：启动后健康检查不通过，执行回滚并记录步骤。

## 常见误区

- 服务起不来就反复重启，不看退出码与日志。
- 直接改生产配置文件，没有备份与变更记录。
- 用 `nohup` 起服务却不做进程托管，机器重启后服务消失。
- Nginx 配了代理但没传真实 IP 与协议头，后端日志全是 127.0.0.1。
- 镜像里包含 `.env` 与密钥，推到公共仓库造成泄露。
- 没有健康检查与回滚方案，发布失败只能现场排查。

## 参考链接

- Linux 命令手册（公开文档）：https://man7.org/linux/man-pages/
- systemd 官方文档：https://systemd.io/
- Nginx 官方文档：https://nginx.org/en/docs/
- Docker 官方文档：https://docs.docker.com/
