# OfferPilot 后端镜像
# 内容：Python 3.13 + FastAPI 运行时 + TeX Live（xelatex，生成简历/报告 PDF）+ 中文字体
# 基础：python:3.13-slim-bookworm（Debian 12，与 Ubuntu 同源，texlive 包名一致）
# 注意：安装 texlive 后镜像体积约 1.5–2GB，这是生成中文 PDF 的必要代价

FROM python:3.13-slim-bookworm

# 环境变量：
#   DEBIAN_FRONTEND=noninteractive  防止 apt 交互卡住
#   PYTHONUNBUFFERED=1              日志实时输出（不缓冲），便于 docker logs 排查
#   PIP_NO_CACHE_DIR=1              不缓存 pip 下载，减小镜像体积
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 系统依赖：
#   texlive-xetex            —— PDF 编译引擎（xelatex）
#   texlive-lang-chinese     —— 中文排版宏包（xeCJK 等）
#   texlive-fonts-recommended —— 常用西文字体
#   fonts-noto-cjk           —— 中文正文字体 Noto Serif CJK SC（简历/报告正文）
#   poppler-utils            —— pdftotext，用于 PDF 文本抽取与校验
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        texlive-xetex \
        texlive-lang-chinese \
        texlive-fonts-recommended \
        fonts-noto-cjk \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/* \
    # 刷新字体缓存，确保 xeCJK 能通过 fontconfig 解析到 Noto CJK
    # （与 .env 中 LATEX_CJK_FONT_PATH 留空、LATEX_CJK_FONT_NAME=Noto Serif CJK SC 配套）
    && fc-cache -fv

WORKDIR /app

# 先单独复制依赖清单并安装，最大化 Docker 层缓存：
# 代码变更时不会重装全部 Python 依赖
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

# 复制后端全部代码：
#   app/        —— 应用源码
#   alembic/    —— 数据库迁移脚本
#   scripts/    —— 数据导入、备份、授权等运维脚本
#   data/       —— 初始数据种子（岗位样本、学习资源 markdown 等）
#   alembic.ini —— 迁移配置
COPY backend/ /app/

# 复制容器启动入口（迁移 → 导入数据 → 启动 uvicorn）
# sed 去 Windows 换行符（CRLF），避免 Linux 下 /bin/bash 执行报错
COPY deploy/scripts/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh

# 后端只在容器网络内监听，不对公网暴露；由 nginx 容器反代
EXPOSE 8000

ENTRYPOINT ["/entrypoint.sh"]
