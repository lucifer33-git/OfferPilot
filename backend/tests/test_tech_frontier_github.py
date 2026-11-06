"""GitHub 采集客户端离线测试：固定 JSON 桩、缓存复用、降级与限流分支。

所有用例使用 httpx.MockTransport 或临时缓存目录，不访问真实 GitHub。
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import httpx
import pytest

from scripts.tech_frontier.github import (
    GitHubError,
    GitHubRateLimitError,
    GitHubSearchClient,
)

FIXTURE = Path(__file__).parent / "fixtures" / "github_search_page.json"
PAYLOAD = json.loads(FIXTURE.read_text(encoding="utf-8"))
SINCE = date(2026, 10, 7)


def _transport(
    payload: dict,
    *,
    status: int = 200,
    headers: dict | None = None,
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status,
            json=payload,
            headers=headers or {"X-RateLimit-Remaining": "9"},
        )

    return httpx.MockTransport(handler)


def _offline_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    return httpx.MockTransport(handler)


def test_fetch_normalizes_and_filters_by_window_and_stars(tmp_path):
    with GitHubSearchClient(
        since=SINCE,
        min_stars=50,
        per_page=50,
        cache_dir=tmp_path,
        transport=_transport(PAYLOAD),
        sleep=lambda _: None,
    ) as client:
        rows, meta = client.fetch(limit=10, max_pages=1)

    assert [row["full_name"] for row in rows] == [
        "acme/alpha",
        "acme/beta",
        "acme/gamma",
    ]
    assert rows[0]["repo_id"] == 101
    assert rows[0]["topics"] == ["ai", "python"]
    assert rows[0]["repo_created_at"] == datetime(2026, 10, 20, 8, 0, 0)
    assert rows[0]["pushed_at"] == datetime(2026, 11, 1, 12, 0, 0)
    assert rows[0]["source"] == "github"
    assert rows[1]["primary_language"] == "TypeScript"
    assert rows[2]["primary_language"] is None
    assert rows[2]["description"] is None
    assert meta["total_count"] == 5
    assert meta["items"] == 3
    assert meta["rate_limit_remaining"] == 9


def test_fetch_uses_fresh_cache_and_avoids_second_request(tmp_path):
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, json=PAYLOAD)

    with GitHubSearchClient(
        since=SINCE,
        min_stars=50,
        cache_dir=tmp_path,
        transport=httpx.MockTransport(handler),
        sleep=lambda _: None,
    ) as client:
        first_rows, first_meta = client.fetch(limit=10, max_pages=1)
        second_rows, second_meta = client.fetch(limit=10, max_pages=1)

    assert len(calls) == 1
    assert [row["repo_id"] for row in first_rows] == [row["repo_id"] for row in second_rows]
    assert first_meta["cache_hits"] == 0
    assert second_meta["cache_hits"] == 1


def test_network_failure_falls_back_to_stale_cache(tmp_path):
    with GitHubSearchClient(
        since=SINCE,
        min_stars=50,
        cache_dir=tmp_path,
        transport=_transport(PAYLOAD),
        sleep=lambda _: None,
    ) as client:
        live_rows, _ = client.fetch(limit=10, max_pages=1)

    # TTL=0 强制把已有缓存视为过期；网络全失败时应回退旧缓存而不是抛错
    with GitHubSearchClient(
        since=SINCE,
        min_stars=50,
        cache_dir=tmp_path,
        cache_ttl_seconds=0,
        max_retries=2,
        transport=_offline_transport(),
        sleep=lambda _: None,
    ) as client:
        rows, meta = client.fetch(limit=10, max_pages=1)

    assert [row["repo_id"] for row in rows] == [row["repo_id"] for row in live_rows]
    assert meta["degraded"] is True
    assert meta["cache_hits"] == 0


def test_rate_limit_raises_when_wait_exceeds_cap(tmp_path):
    headers = {
        "X-RateLimit-Remaining": "0",
        "X-RateLimit-Reset": "9999999999",
    }
    with GitHubSearchClient(
        since=SINCE,
        min_stars=50,
        cache_dir=tmp_path,
        max_wait_seconds=0,
        transport=_transport(PAYLOAD, status=403, headers=headers),
        sleep=lambda _: None,
    ) as client, pytest.raises(GitHubRateLimitError):
        client.fetch(limit=10, max_pages=1)


def test_non_rate_limit_403_raises_http_error(tmp_path):
    with GitHubSearchClient(
        since=SINCE,
        min_stars=50,
        cache_dir=tmp_path,
        transport=_transport(PAYLOAD, status=403),
        sleep=lambda _: None,
    ) as client, pytest.raises(GitHubError, match="HTTP 403"):
        client.fetch(limit=10, max_pages=1)
