"""GitHub 公开 Search API 客户端：本地缓存、网络退避与限流降级。

行为约定：
- 只调用公开的 `GET /search/repositories`，不访问需要登录的接口，不抓取 HTML；
- 未认证即可调用（GitHub Search 限流约 10 次/分钟）；可选 `GITHUB_TOKEN` 仅用于提高限额；
- 成功响应按「查询 + 页码」写入本地缓存，TTL 内直接复用；
- 网络失败按指数退避重试，耗尽后回退到过期缓存（标记 degraded）；
- 触发 403/429 限流时读取 `X-RateLimit-Remaining` / `X-RateLimit-Reset` /
  `Retry-After`；等待时间超过上限则直接报错，由调用方降级到离线导入。
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from datetime import UTC, date
from pathlib import Path
from typing import Any

import httpx

from scripts.tech_frontier.common import (
    DEFAULT_CACHE_DIR,
    iso_cst,
    normalize_item,
    parse_github_time,
    utcnow,
)

GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"
DEFAULT_USER_AGENT = "OfferPilot-tech-frontier"


class GitHubError(RuntimeError):
    """GitHub 采集失败（网络、HTTP 或响应结构异常）。"""


class GitHubRateLimitError(GitHubError):
    """限流且等待时间超过配置上限。"""


class GitHubSearchClient:
    def __init__(
        self,
        *,
        since: date,
        min_stars: int = 50,
        per_page: int = 50,
        cache_dir: Path | str | None = DEFAULT_CACHE_DIR,
        cache_ttl_seconds: int = 21600,
        token: str = "",
        timeout_seconds: float = 20.0,
        max_retries: int = 3,
        backoff_seconds: float = 1.0,
        max_wait_seconds: float = 90.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 1 <= per_page <= 100:
            raise ValueError("per_page 必须在 1–100 之间")
        if max_retries < 1:
            raise ValueError("max_retries 必须 ≥ 1")
        self.since = since
        self.min_stars = min_stars
        self.per_page = per_page
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.cache_ttl_seconds = cache_ttl_seconds
        self.token = token
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.max_wait_seconds = max_wait_seconds
        self._sleep = sleep
        self._client = httpx.Client(
            timeout=timeout_seconds,
            transport=transport,
            headers=self._headers(),
        )

    def __enter__(self) -> GitHubSearchClient:
        return self

    def __exit__(self, *_: object) -> None:
        self._client.close()

    @property
    def query(self) -> str:
        return f"pushed:>={self.since.isoformat()} stars:>={self.min_stars} fork:false"

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": DEFAULT_USER_AGENT,
        }
        # 令牌只放在请求头，不写日志、不落快照
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def fetch(
        self, *, limit: int, max_pages: int = 3
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """抓取最近活跃仓库，返回 (归一化行, 采集元信息)。"""
        if limit < 1:
            raise ValueError("limit 必须 ≥ 1")
        if max_pages < 1:
            raise ValueError("max_pages 必须 ≥ 1")

        raw_by_id: dict[int, dict[str, Any]] = {}
        fetched_times = []
        requests = 0
        cache_hits = 0
        pages = 0
        partial = False
        partial_reason = None
        degraded = False
        total_count = None
        rate_limit_remaining = None
        rate_limit_reset = None

        for page in range(1, max_pages + 1):
            if len(raw_by_id) >= limit:
                break
            try:
                payload, fetched_at, page_meta = self._fetch_page(page)
            except GitHubError as exc:
                if raw_by_id:
                    # 前几页已拿到数据：保留已抓取部分，明确标记 partial
                    partial = True
                    partial_reason = str(exc)
                    break
                raise
            pages += 1
            requests += 1 if not page_meta.get("cache_hit") else 0
            cache_hits += 1 if page_meta.get("cache_hit") else 0
            degraded = degraded or bool(page_meta.get("degraded"))
            if page_meta.get("rate_limit_remaining") is not None:
                rate_limit_remaining = page_meta["rate_limit_remaining"]
            if page_meta.get("rate_limit_reset") is not None:
                rate_limit_reset = page_meta["rate_limit_reset"]
            if fetched_at is not None:
                fetched_times.append(fetched_at)
            if payload.get("total_count") is not None:
                total_count = int(payload["total_count"])
            for raw in payload.get("items") or []:
                if not isinstance(raw, dict):
                    continue
                try:
                    repo_id = int(raw.get("id"))
                except (TypeError, ValueError):
                    continue
                raw_by_id[repo_id] = raw

        collected_at = max(fetched_times) if fetched_times else utcnow()
        rows: list[dict[str, Any]] = []
        for raw in list(raw_by_id.values())[:limit]:
            normalized = normalize_item(raw, collected_at=collected_at, source="github")
            if normalized is None:
                continue
            # 双重校验：只保留符合「近期活跃 + 热度阈值」的公开仓库
            pushed_at = normalized.get("pushed_at")
            if pushed_at is None or pushed_at.date() < self.since:
                continue
            if normalized["stars"] < self.min_stars:
                continue
            rows.append(normalized)

        return rows, {
            "query": self.query,
            "since": self.since.isoformat(),
            "min_stars": self.min_stars,
            "pages": pages,
            "requests": requests,
            "cache_hits": cache_hits,
            "degraded": degraded,
            "partial": partial,
            "partial_reason": partial_reason,
            "total_count": total_count,
            "rate_limit_remaining": rate_limit_remaining,
            "rate_limit_reset": rate_limit_reset,
            "collected_at": collected_at,
            "collected_at_iso": iso_cst(collected_at),
            "items": len(rows),
        }

    # ------------------------------------------------------------ 单页取数
    def _fetch_page(
        self, page: int
    ) -> tuple[dict[str, Any], Any, dict[str, Any]]:
        cached = self._read_cache(page, allow_stale=False)
        if cached is not None:
            payload, fetched_at = cached
            return payload, fetched_at, {"cache_hit": True, "degraded": False}

        try:
            payload, fetched_at, meta = self._request_with_retries(page)
        except GitHubError as exc:
            stale = self._read_cache(page, allow_stale=True)
            if stale is not None:
                payload, fetched_at = stale
                return payload, fetched_at, {
                    "cache_hit": False,
                    "degraded": True,
                    "error": str(exc),
                }
            raise
        self._write_cache(page, payload, fetched_at)
        return payload, fetched_at, meta

    def _request_with_retries(
        self, page: int
    ) -> tuple[dict[str, Any], Any, dict[str, Any]]:
        attempts = 0
        rate_limit_retried = False
        while True:
            try:
                response = self._client.get(
                    GITHUB_SEARCH_URL,
                    params={
                        "q": self.query,
                        "sort": "stars",
                        "order": "desc",
                        "per_page": self.per_page,
                        "page": page,
                    },
                )
            except httpx.HTTPError as exc:
                attempts += 1
                if attempts >= self.max_retries:
                    raise GitHubError(
                        f"GitHub API 网络不可达：{type(exc).__name__}"
                    ) from exc
                self._sleep(self.backoff_seconds * (2 ** (attempts - 1)))
                continue

            meta = self._response_meta(response)
            if response.status_code == 200:
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise GitHubError("GitHub 返回非法 JSON") from exc
                if not isinstance(payload, dict) or not isinstance(
                    payload.get("items"), list
                ):
                    raise GitHubError("GitHub 响应缺少 items 数组")
                return payload, utcnow(), meta

            if response.status_code in {403, 429}:
                wait = self._rate_limit_wait(response)
                if wait is not None:
                    if rate_limit_retried or wait > self.max_wait_seconds:
                        raise GitHubRateLimitError(
                            "GitHub 限流，等待时间超过上限"
                            f"（wait={wait:.0f}s, max_wait={self.max_wait_seconds:.0f}s）"
                        )
                    self._sleep(wait)
                    rate_limit_retried = True
                    continue
                raise GitHubError(f"GitHub API 拒绝请求：HTTP {response.status_code}")

            if response.status_code >= 500:
                attempts += 1
                if attempts >= self.max_retries:
                    raise GitHubError(
                        f"GitHub API 上游异常：HTTP {response.status_code}"
                    )
                self._sleep(self.backoff_seconds * (2 ** (attempts - 1)))
                continue

            raise GitHubError(f"GitHub API 返回 HTTP {response.status_code}")

    @staticmethod
    def _response_meta(response: httpx.Response) -> dict[str, Any]:
        def _int(name: str) -> int | None:
            raw = response.headers.get(name)
            if raw is None:
                return None
            try:
                return int(raw)
            except ValueError:
                return None

        return {
            "status": response.status_code,
            "rate_limit_remaining": _int("X-RateLimit-Remaining"),
            "rate_limit_reset": _int("X-RateLimit-Reset"),
        }

    @staticmethod
    def _rate_limit_wait(response: httpx.Response) -> float | None:
        """返回需要等待的秒数；不是限流响应时返回 None。"""
        retry_after = response.headers.get("Retry-After")
        reset = response.headers.get("X-RateLimit-Reset")
        remaining = response.headers.get("X-RateLimit-Remaining")

        if response.status_code == 429:
            if retry_after:
                try:
                    return float(retry_after)
                except ValueError:
                    return 60.0
            if reset:
                try:
                    return max(0.0, float(reset) - time.time())
                except ValueError:
                    return 60.0
            return 60.0

        # 403 既可能是限流，也可能是权限拒绝
        if remaining is not None:
            try:
                if int(remaining) <= 0:
                    if reset:
                        return max(0.0, float(reset) - time.time())
                    return 60.0
            except ValueError:
                return None
        if reset and "rate limit" in response.text.lower():
            try:
                return max(0.0, float(reset) - time.time())
            except ValueError:
                return 60.0
        return None

    # ------------------------------------------------------------ 本地缓存
    def _cache_key(self, page: int) -> str:
        raw = f"{self.query}|{self.per_page}|{page}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]

    def _cache_path(self, page: int) -> Path | None:
        if self.cache_dir is None:
            return None
        return self.cache_dir / f"search_{self._cache_key(page)}.json"

    def _read_cache(
        self, page: int, *, allow_stale: bool
    ) -> tuple[dict[str, Any], Any] | None:
        path = self._cache_path(page)
        if path is None or not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            fetched_at = parse_github_time(data.get("fetched_at"), field="缓存时间")
            payload = data.get("payload")
            if fetched_at is None or not isinstance(payload, dict):
                return None
            age = (utcnow() - fetched_at).total_seconds()
            if not allow_stale and age > self.cache_ttl_seconds:
                return None
            return payload, fetched_at
        except (OSError, ValueError):
            return None

    def _write_cache(self, page: int, payload: dict[str, Any], fetched_at: Any) -> None:
        path = self._cache_path(page)
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            # 缓存时间必须带时区，否则 _read_cache 的 ISO 解析会拒绝
            moment = (
                fetched_at.replace(tzinfo=UTC)
                if fetched_at.tzinfo is None
                else fetched_at
            )
            tmp.write_text(
                json.dumps(
                    {
                        "fetched_at": moment.isoformat(),
                        "payload": payload,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            tmp.replace(path)
        except OSError:
            # 缓存失败不影响本次采集（只读数据，可重新请求）
            return


__all__ = [
    "GITHUB_SEARCH_URL",
    "GitHubError",
    "GitHubRateLimitError",
    "GitHubSearchClient",
]
