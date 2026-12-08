#!/usr/bin/env bash
# OfferPilot 后端容器启动入口
# 流程：准备持久化目录 → 数据库迁移 → 导入初始数据 → 启动 uvicorn
# 设计为幂等：容器重启 / 重复执行不会重复建表、不会重复导入数据
#
# 失败策略：
#   - 数据库迁移失败 → 直接退出（数据库结构不对，服务不能起）
#   - 初始数据导入失败 → 仅告警，继续启动（保证注册/登录可用，看板数据缺失可后补）
set -euo pipefail

cd /app

# 1) 准备持久化目录（挂载的 volume 首次为空时需要创建子目录）
mkdir -p /data/storage /data/logs
echo "[entrypoint] 持久化目录就绪：/data (app.db / storage / logs)"

# 2) 数据库迁移：把表结构升到最新版本（幂等）
echo "[entrypoint] (1/3) 执行数据库迁移 alembic upgrade head ..."
alembic upgrade head
echo "[entrypoint] 当前数据库版本："
alembic current

# 3) 导入初始数据：岗位样本 / 市场统计 / 学习资源 / 技术前沿
#    脚本本身幂等，失败不阻断启动，仅打印告警
echo "[entrypoint] (2/3) 导入初始数据（幂等，可重复执行）..."
python scripts/import_jobs_samples.py      || echo "[entrypoint][WARN] import_jobs_samples 失败，看板岗位数据可能缺失"
python scripts/import_market_stats.py      || echo "[entrypoint][WARN] import_market_stats 失败，市场统计可能缺失"
python scripts/import_learning_resources.py || echo "[entrypoint][WARN] import_learning_resources 失败，学习资源库可能为空"
python scripts/import_tech_frontier.py     || echo "[entrypoint][WARN] import_tech_frontier 失败，技术前沿面板可能为空"

# 4) 启动后端：单 worker（硬约束，见 app/core/rate_limit.py ensure_single_process）
#    --workers 1 显式声明；监听 0.0.0.0 使同 docker 网络的 nginx 可达
echo "[entrypoint] (3/3) 启动 uvicorn（单 worker，0.0.0.0:8000）..."
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
