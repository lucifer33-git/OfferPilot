"""统一日志配置：控制台 + 轮转文件，所有记录带 request_id。

- 文件默认落 `backend/logs/app.log`，按 `LOG_MAX_BYTES` / `LOG_BACKUP_COUNT` 轮转；
- 未捕获异常由 `app.core.errors` 的全局处理器用 `logger.exception` 记录，
  与其他日志使用同一格式，便于按 request_id 串联请求与堆栈；
- 测试进程默认不落文件（`Settings.file_logging_enabled`），避免污染仓库。
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import settings
from app.utils.context import get_request_id

BACKEND_ROOT = Path(__file__).resolve().parents[2]
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s request_id=%(request_id)s %(message)s"

_CONFIGURED = False


class RequestIdFilter(logging.Filter):
    """把当前请求的 request_id 注入每条日志；后台任务没有请求时显示 `-`。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


def log_dir_path() -> Path:
    path = Path(settings.log_dir)
    if not path.is_absolute():
        path = BACKEND_ROOT / path
    return path


def setup_logging() -> None:
    """进程级初始化；重复调用幂等。"""
    global _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True

    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)

    request_filter = RequestIdFilter()
    formatter = logging.Formatter(LOG_FORMAT)

    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(formatter)
    console.addFilter(request_filter)
    root.addHandler(console)

    if not settings.file_logging_enabled:
        return
    try:
        directory = log_dir_path()
        directory.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            directory / settings.log_file_name,
            maxBytes=settings.log_max_bytes,
            backupCount=settings.log_backup_count,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        file_handler.addFilter(request_filter)
        root.addHandler(file_handler)
    except OSError as exc:
        # 日志目录不可写不应阻断服务启动，但要明确告知运维
        sys.stderr.write(f"[logging] 无法写入日志文件，已降级为仅控制台输出：{exc}\n")


__all__ = ["LOG_FORMAT", "RequestIdFilter", "log_dir_path", "setup_logging"]
