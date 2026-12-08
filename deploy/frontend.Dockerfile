# OfferPilot 前端镜像（多阶段构建）
# 阶段一 builder：用 Node 24 打包 Vue 前端 → 产出 dist/
# 阶段二 runner  ：用 nginx:alpine 托管静态文件 + 反代 /api/v1 到后端
#
# 前端构建不需要任何 VITE_ 环境变量：
#   - 生产包统一请求相对路径 /api/v1，由同机 nginx 反代到后端容器
#   - mock 仅在 vite dev server 生效（import.meta.env.DEV），构建时静态剔除

# ---------- 构建阶段 ----------
FROM node:24-bookworm-slim AS builder

WORKDIR /build

# 先装依赖（层缓存：lock 不变则不重装）
COPY frontend/package.json frontend/package-lock.json /build/
RUN npm ci

# 复制前端源码并打包
COPY frontend/ /build/
RUN npm run build

# ---------- 运行阶段 ----------
FROM nginx:alpine

# 前端静态产物
COPY --from=builder /build/dist /usr/share/nginx/html

# nginx 站点配置：托管前端 + 反代 /api/v1 → backend:8000
# 覆盖镜像默认的 /etc/nginx/conf.d/default.conf
COPY deploy/nginx/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

# nginx:alpine 默认以前台模式启动，无需额外 CMD
