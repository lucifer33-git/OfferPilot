"""参考链接抓取：URL 安全校验 → robots.txt → 流式下载 → HTML 清洗为 markdown。

安全边界：
- 仅 http/https；拒绝 userinfo、file://、非 80/443 端口、私网/回环/单标签内网域名；
- 每次重定向都重新校验目标地址，避免绕过 SSRF 限制；
- 体积上限、超时、Content-Type 校验；
- robots.txt 明确 Disallow 时返回可读错误；
- 对外只返回清洗后的 markdown，绝不返回原始 HTML。
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import re
import socket
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import settings
from app.core.errors import ApiError

logger = logging.getLogger("app.learning.fetch")

USER_AGENT = "OfferPilotLearningBot/1.0 (+https://offerpilot.local/bot)"
MAX_REDIRECTS = 3
CACHE_TTL = timedelta(hours=6)
MAX_LINE_CHARS = 2000
_ALLOWED_PORTS = {"http": 80, "https": 443}
_ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}

Resolver = Callable[[str], list[str]]


@dataclass
class FetchResult:
    url: str
    title: str
    markdown: str
    content_type: str
    fetched_at: datetime


class _MarkdownParser(HTMLParser):
    """最小 HTML→Markdown 转换：剥离脚本/样式/导航等噪音，保留正文结构。"""

    SKIP_TAGS = {
        "script",
        "style",
        "noscript",
        "iframe",
        "svg",
        "canvas",
        "template",
        "nav",
        "header",
        "footer",
        "aside",
        "form",
        "button",
        "select",
        "textarea",
    }
    BLOCK_TAGS = {
        "p",
        "div",
        "section",
        "article",
        "main",
        "ul",
        "ol",
        "li",
        "table",
        "tr",
        "td",
        "th",
        "blockquote",
    }
    HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
    VOID_TAGS = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
    HIDDEN_STYLE_RE = re.compile(
        r"(?:display\s*:\s*none|visibility\s*:\s*hidden)", re.IGNORECASE
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip_depth = 0
        self._in_title = False
        self._title_buffer: list[str] = []
        self._link_href: str | None = None
        self._link_text: list[str] = []
        self._first_heading = ""
        self._heading_buffer: list[str] | None = None
        self._hidden_stack: list[str] = []

    def _is_hidden(self, attributes: dict[str, str | None]) -> bool:
        if "hidden" in attributes:
            return True
        if str(attributes.get("aria-hidden") or "").strip().lower() == "true":
            return True
        style = str(attributes.get("style") or "")
        return bool(self.HIDDEN_STYLE_RE.search(style))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attributes = dict(attrs)
        if self._hidden_stack:
            if tag not in self.VOID_TAGS:
                self._hidden_stack.append(tag)
            return
        if self._is_hidden(attributes):
            if tag not in self.VOID_TAGS:
                self._hidden_stack.append(tag)
            return
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "meta" and attributes.get("property") == "og:title":
            if not self.title and attributes.get("content"):
                self.title = str(attributes["content"]).strip()
            return
        if tag == "a":
            href = (attributes.get("href") or "").strip()
            self._link_href = href if is_absolute_http_url(href) else None
            self._link_text = []
            return
        if tag in self.HEADING_TAGS:
            level = int(tag[1])
            self.parts.append(f"\n\n{'#' * level} ")
            self._heading_buffer = []
            return
        if tag == "li":
            self.parts.append("\n- ")
            return
        if tag == "pre":
            self.parts.append("\n\n```\n")
            return
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._hidden_stack:
            if tag in self._hidden_stack:
                index = len(self._hidden_stack) - self._hidden_stack[::-1].index(tag) - 1
                del self._hidden_stack[index:]
            return
        if tag in self.SKIP_TAGS:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = False
            if not self.title:
                self.title = " ".join("".join(self._title_buffer).split())
            return
        if tag == "a":
            text = " ".join("".join(self._link_text).split())
            if text:
                if self._link_href:
                    self.parts.append(f"[{text}]({self._link_href})")
                else:
                    self.parts.append(text)
            self._link_href = None
            self._link_text = []
            return
        if tag == "pre":
            self.parts.append("\n```\n")
            return
        if tag in self.HEADING_TAGS:
            if self._heading_buffer:
                heading = " ".join("".join(self._heading_buffer).split())
                if heading and not self._first_heading:
                    self._first_heading = heading
            self._heading_buffer = None
            self.parts.append("\n\n")
            return

    def handle_data(self, data: str) -> None:
        if self._hidden_stack or self._skip_depth:
            return
        if self._in_title:
            self._title_buffer.append(data)
            return
        if self._heading_buffer is not None:
            self._heading_buffer.append(data)
        text = data if self._link_href else " ".join(data.split())
        if not text:
            return
        if self._link_href:
            self._link_text.append(text)
            return
        self.parts.append(text)

    def markdown(self) -> str:
        raw = "".join(self.parts)
        raw = re.sub(r"[ \t]+\n", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        lines: list[str] = []
        for line in raw.split("\n"):
            if len(line) <= MAX_LINE_CHARS:
                lines.append(line)
            else:
                lines.extend(
                    line[index : index + MAX_LINE_CHARS]
                    for index in range(0, len(line), MAX_LINE_CHARS)
                )
        return "\n".join(lines).strip()


def is_absolute_http_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return sorted({str(info[4][0]) for info in infos})


def _is_private_ip(value: str) -> bool:
    address = ipaddress.ip_address(value)
    return (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
    )


def validate_reference_url(url: str, *, resolver: Resolver | None = None) -> str:
    """校验并返回规范化 URL；不合法统一 70014。"""
    candidate = (url or "").strip()
    if not candidate or len(candidate) > 512:
        raise ApiError(70014, "参考链接为空或过长（最多 512 字符）")
    parsed = urlparse(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in _ALLOWED_PORTS:
        raise ApiError(70014, "仅支持 http/https 链接")
    if parsed.username or parsed.password:
        raise ApiError(70014, "链接不能包含账号信息")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ApiError(70014, "链接缺少域名")
    if host == "localhost" or host.endswith(".localhost"):
        raise ApiError(70014, "不允许抓取本机地址")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ApiError(70014, "端口不合法") from exc
    if port is not None and port != _ALLOWED_PORTS[scheme]:
        raise ApiError(70014, "仅允许标准端口 80/443")

    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        literal_ip = None
    if literal_ip is not None:
        if _is_private_ip(str(literal_ip)):
            raise ApiError(70014, "不允许抓取内网或保留地址")
    else:
        if "." not in host:
            raise ApiError(70014, "不允许抓取内网主机名")
        try:
            addresses = (resolver or _default_resolver)(host)
        except OSError as exc:
            raise ApiError(70019, "域名解析失败") from exc
        if not addresses:
            raise ApiError(70019, "域名解析失败")
        for address in addresses:
            try:
                if _is_private_ip(address):
                    raise ApiError(70014, "链接解析到内网或保留地址")
            except ValueError as exc:
                raise ApiError(70014, "域名解析结果不合法") from exc

    return parsed.geturl()


def _robots_allows(robots_text: str, path: str) -> bool:
    """按最长匹配判断 Allow/Disallow（简化的 robots 规则）。"""
    rules: list[tuple[bool, str]] = []
    applies = False
    for raw_line in robots_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            applies = value == "*" or "offerpilot" in value.lower()
            continue
        if not applies:
            continue
        if key == "disallow" and value:
            rules.append((False, value))
        elif key == "allow" and value:
            rules.append((True, value))
    if not rules:
        return True
    matched = [(allow, len(rule)) for allow, rule in rules if path.startswith(rule)]
    if not matched:
        return True
    matched.sort(key=lambda item: (item[1], item[0]))
    return matched[-1][0]


def _assert_robots(client: httpx.Client, url: str) -> None:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        response = client.get(robots_url)
    except httpx.TimeoutException:
        logger.info("robots.txt 请求超时，按允许处理：%s", robots_url)
        return
    except httpx.HTTPError as exc:
        logger.info("robots.txt 不可用（%s），按允许处理", exc)
        return
    if response.status_code in (401, 403):
        raise ApiError(70015, "来源站点通过 robots.txt 明确拒绝抓取")
    if response.status_code >= 400:
        return
    content = response.content[:200_000].decode("utf-8", errors="ignore")
    path = parsed.path or "/"
    if not _robots_allows(content, path):
        raise ApiError(70015, "robots.txt 明确禁止抓取该页面")


def html_to_markdown(html_text: str) -> tuple[str, str]:
    """返回 (标题, markdown)；正文为空时抛 70018。"""
    parser = _MarkdownParser()
    parser.feed(html_text)
    parser.close()
    markdown = parser.markdown()
    if not markdown:
        raise ApiError(70018, "页面正文为空或无法解析")
    title = parser.title.strip() or parser._first_heading
    return title[:300], markdown


def _cache_key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def _read_cache(cache_dir: Path, url: str) -> FetchResult | None:
    path = cache_dir / f"{_cache_key(url)}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        fetched_at = datetime.fromisoformat(payload["fetched_at"])
        if datetime.now(UTC) - fetched_at > CACHE_TTL:
            return None
        return FetchResult(
            url=payload["url"],
            title=payload["title"],
            markdown=payload["markdown"],
            content_type=payload["content_type"],
            fetched_at=fetched_at,
        )
    except (OSError, ValueError, KeyError):
        return None


def _write_cache(cache_dir: Path, result: FetchResult) -> None:
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        path = cache_dir / f"{_cache_key(result.url)}.json"
        path.write_text(
            json.dumps(
                {
                    "url": result.url,
                    "title": result.title,
                    "markdown": result.markdown,
                    "content_type": result.content_type,
                    "fetched_at": result.fetched_at.isoformat(),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except OSError:
        # 缓存只是优化，写失败不影响本次导入
        logger.info("抓取缓存写入失败：%s", result.url)


def fetch_reference(
    url: str,
    *,
    client: httpx.Client | None = None,
    resolver: Resolver | None = None,
    cache_dir: Path | None | object = ...,
) -> FetchResult:
    """抓取并清洗网页；所有失败都抛出带明确错误码的 ApiError。"""
    resolved_cache = (
        Path(settings.learning_fetch_cache_dir) if cache_dir is ... else cache_dir
    )
    validated = validate_reference_url(url, resolver=resolver)

    if resolved_cache is not None:
        cached = _read_cache(Path(resolved_cache), validated)
        if cached is not None:
            return cached

    timeout = settings.learning_fetch_timeout_seconds
    max_bytes = settings.learning_fetch_max_bytes
    owns_client = client is None
    http = client or httpx.Client(
        follow_redirects=False,
        timeout=httpx.Timeout(timeout),
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"},
    )
    try:
        _assert_robots(http, validated)
        current = validated
        response: httpx.Response | None = None
        for _ in range(MAX_REDIRECTS + 1):
            try:
                request = http.build_request("GET", current, headers={"Accept": "text/html"})
                response = http.send(request, stream=True)
            except httpx.TimeoutException as exc:
                raise ApiError(70016, "抓取超时，请稍后重试") from exc
            except httpx.HTTPError as exc:
                raise ApiError(70019, f"抓取失败：{exc}") from exc

            if response.is_redirect:
                location = response.headers.get("location")
                response.close()
                if not location:
                    raise ApiError(70019, "来源站点返回了无目标的重定向")
                next_url = urljoin(current, location)
                try:
                    current = validate_reference_url(next_url, resolver=resolver)
                except ApiError:
                    response.close()
                    raise
                continue
            break

        if response is None:
            raise ApiError(70019, "抓取失败")
        try:
            if response.status_code in (401, 403):
                raise ApiError(70015, "来源站点拒绝访问该页面")
            if response.status_code >= 400:
                raise ApiError(70019, f"来源站点返回 HTTP {response.status_code}")

            content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            if content_type not in _ALLOWED_CONTENT_TYPES:
                raise ApiError(70018, f"不支持的 Content-Type：{content_type or '未知'}")

            length = response.headers.get("content-length")
            if length and length.isdigit() and int(length) > max_bytes:
                raise ApiError(70017, f"页面超过 {max_bytes} 字节上限")

            chunks: list[bytes] = []
            total = 0
            try:
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > max_bytes:
                        raise ApiError(70017, f"页面超过 {max_bytes} 字节上限")
                    chunks.append(chunk)
            except httpx.TimeoutException as exc:
                raise ApiError(70016, "抓取超时，请稍后重试") from exc
            except httpx.HTTPError as exc:
                raise ApiError(70019, f"下载失败：{exc}") from exc
        finally:
            response.close()

        body = b"".join(chunks)
        encoding = response.encoding or "utf-8"
        try:
            html_text = body.decode(encoding, errors="replace")
        except LookupError:
            html_text = body.decode("utf-8", errors="replace")

        title, markdown = html_to_markdown(html_text)
        result = FetchResult(
            url=current,
            title=title,
            markdown=markdown[:200_000],
            content_type=content_type,
            fetched_at=datetime.now(UTC),
        )
        if resolved_cache is not None:
            _write_cache(Path(resolved_cache), result)
        return result
    finally:
        if owns_client:
            http.close()


__all__ = [
    "FetchResult",
    "fetch_reference",
    "html_to_markdown",
    "is_absolute_http_url",
    "validate_reference_url",
]
