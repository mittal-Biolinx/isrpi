"""Polite HTTP fetcher.

* Obeys robots.txt (and its Crawl-delay). If robots.txt cannot be read because
  of a server error or timeout we treat the host as DISALLOWED (fail closed);
  a 404 robots.txt means no restrictions, per the robots standard.
* Per-host minimum delay between requests.
* Conditional GET (ETag / Last-Modified) and content hashing so unchanged
  pages are not re-processed.
* Never sends credentials, never solves CAPTCHAs; bot-wall / login pages are
  detected and recorded as blocked.
"""
from __future__ import annotations

import hashlib
import time
import urllib.robotparser
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx

from ...config import settings

BOTWALL_MARKERS = ["access denied", "captcha", "are you a robot", "verify you are human", "cf-challenge",
                   "anubis", "checking your browser", "enable javascript and cookies"]


@dataclass
class FetchResult:
    url: str
    final_url: str = ""
    status: int | None = None
    content_type: str = ""
    body: bytes = b""
    text: str = ""
    etag: str = ""
    last_modified: str = ""
    content_hash: str = ""
    not_modified: bool = False
    robots_allowed: bool = True
    blocked_reason: str = ""
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.status is not None and 200 <= self.status < 300 and not self.blocked_reason and not self.error


@dataclass
class _Robots:
    parser: urllib.robotparser.RobotFileParser | None
    allow_all: bool = False
    deny_all: bool = False
    delay: float | None = None
    reason: str = ""


RETRYABLE = (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadError)


@dataclass
class Fetcher:
    user_agent: str = field(default_factory=lambda: settings.user_agent)
    min_delay: float = field(default_factory=lambda: settings.crawl_delay_seconds)
    timeout: float = field(default_factory=lambda: settings.crawl_timeout_seconds)
    max_bytes: int = field(default_factory=lambda: settings.crawl_max_bytes)
    transport: httpx.BaseTransport | None = None
    _robots: dict[str, _Robots] = field(default_factory=dict)
    _last: dict[str, float] = field(default_factory=dict)
    sleeper: callable = time.sleep

    def __post_init__(self):
        self.client = httpx.Client(
            headers={"User-Agent": self.user_agent, "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.5"},
            timeout=self.timeout, follow_redirects=True, transport=self.transport)

    def close(self):
        self.client.close()

    # ------------------------------------------------------------ robots
    def _origin(self, url: str) -> str:
        p = urlsplit(url)
        return f"{p.scheme}://{p.netloc}"

    def robots_for(self, url: str) -> _Robots:
        origin = self._origin(url)
        if origin in self._robots:
            return self._robots[origin]
        rp = urllib.robotparser.RobotFileParser()
        rb = None
        for attempt in range(2):  # one polite retry for slow or flaky servers, then fail closed
            try:
                self._throttle(origin)
                r = self.client.get(origin + "/robots.txt")
                if r.status_code in (401, 403):
                    rb = _Robots(None, deny_all=True, reason=f"robots.txt returned HTTP {r.status_code} (access refused)")
                elif r.status_code >= 500:
                    rb = _Robots(None, deny_all=True, reason=f"robots.txt returned server error HTTP {r.status_code}")
                    continue
                elif r.status_code >= 400:
                    rb = _Robots(None, allow_all=True)
                else:
                    rp.parse(r.text.splitlines())
                    delay = rp.crawl_delay(self.user_agent)
                    rb = _Robots(rp, delay=float(delay) if delay else None)
                break
            except httpx.HTTPError as e:
                rb = _Robots(None, deny_all=True, reason=f"robots.txt could not be read ({type(e).__name__})")
        self._robots[origin] = rb
        return rb

    def allowed(self, url: str) -> bool:
        rb = self.robots_for(url)
        if rb.deny_all:
            return False
        if rb.allow_all or rb.parser is None:
            return True
        return rb.parser.can_fetch(self.user_agent, url)

    def sitemaps(self, url: str) -> list[str]:
        rb = self.robots_for(url)
        if rb.parser is None:
            return []
        return list(rb.parser.site_maps() or [])

    # ------------------------------------------------------------ throttle
    def _throttle(self, origin: str):
        rb = self._robots.get(origin)
        delay = max(self.min_delay, (rb.delay if rb and rb.delay else 0))
        last = self._last.get(origin)
        if last is not None:
            wait = delay - (time.monotonic() - last)
            if wait > 0:
                self.sleeper(wait)
        self._last[origin] = time.monotonic()

    # ------------------------------------------------------------ fetch
    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        res = FetchResult(url=url)
        if not self.allowed(url):
            res.robots_allowed = False
            rb = self.robots_for(url)
            res.blocked_reason = rb.reason or "robots.txt disallows this page"
            return res
        headers = {}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        for attempt in range(2):  # retry once on a dropped or timed-out connection
            self._throttle(self._origin(url))
            res = self._get(url, headers, res)
            if not (res.error and res.error.split(":")[0] in {c.__name__ for c in RETRYABLE} | {"ReadTimeout", "ConnectTimeout", "PoolTimeout", "WriteTimeout"}):
                break
            if attempt == 0:
                res = FetchResult(url=url)
        if res.error and url.startswith("http://") and not getattr(self, "_upgrading", False):
            # Many institute sites listed as http:// only answer properly on https://
            self._upgrading = True
            try:
                alt = self.fetch("https://" + url[len("http://"):], etag, last_modified)
            finally:
                self._upgrading = False
            if alt.ok or alt.not_modified:
                return alt
        if res.error or res.not_modified or res.body is None:
            return res
        return self._classify(res)

    def _get(self, url: str, headers: dict, res: "FetchResult") -> "FetchResult":
        try:
            with self.client.stream("GET", url, headers=headers) as r:
                res.status = r.status_code
                res.final_url = str(r.url)
                res.content_type = r.headers.get("content-type", "").split(";")[0].strip().lower()
                res.etag = r.headers.get("etag", "")
                res.last_modified = r.headers.get("last-modified", "")
                if r.status_code == 304:
                    res.not_modified = True
                    return res
                chunks, size = [], 0
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > self.max_bytes:
                        res.error = f"response larger than {self.max_bytes} bytes; truncated and skipped"
                        return res
                    chunks.append(chunk)
                res.body = b"".join(chunks)
                if "html" in res.content_type or "text" in res.content_type or not res.content_type:
                    enc = r.encoding or "utf-8"
                    try:
                        res.text = res.body.decode(enc, errors="replace")
                    except LookupError:
                        res.text = res.body.decode("utf-8", errors="replace")
        except httpx.HTTPError as e:
            res.error = f"{type(e).__name__}: {e}" if str(e) else type(e).__name__
        return res

    def _classify(self, res: "FetchResult") -> "FetchResult":
        res.content_hash = hashlib.sha256(res.body).hexdigest()
        if res.status in (401, 403, 429, 503):
            res.blocked_reason = f"HTTP {res.status}"
        elif res.text and len(res.text) < 20000:
            low = res.text.lower()
            if any(m in low for m in BOTWALL_MARKERS) and ("<form" in low or "challenge" in low or "access denied" in low):
                res.blocked_reason = "bot protection / challenge page detected (not bypassed)"
        if res.text and _looks_like_login(res.text):
            res.blocked_reason = res.blocked_reason or "login required (not bypassed)"
        return res


def _looks_like_login(html: str) -> bool:
    low = html.lower()
    return 'type="password"' in low and ("login" in low or "sign in" in low) and low.count("<a ") < 15
