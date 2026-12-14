"""A slow, polite crawler.

Rules it follows so the help center's server is never overloaded:
- one request at a time, with a pause between requests (default 1.5 s)
- obeys robots.txt (and its Crawl-delay if it sets one)
- backs off and retries on 429 / 5xx, honouring Retry-After
- saves after every article, so a stopped crawl picks up where it left off
"""

from __future__ import annotations

import asyncio
import logging
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from .models import Article
from .parser import parse_article_html
from .sitemap import SitemapEntry, parse_sitemap

log = logging.getLogger("brain.crawler")

USER_AGENT = "KnowledgeBrainStudentProject/0.1 (polite crawler; 1 request at a time)"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class PoliteCrawler:
    def __init__(
        self,
        client: httpx.AsyncClient,
        delay: float = 1.5,
        max_retries: int = 3,
        user_agent: str = USER_AGENT,
    ) -> None:
        self.client = client
        self.delay = delay
        self.max_retries = max_retries
        self.user_agent = user_agent
        self.robots: RobotFileParser | None = None
        self._last_request = 0.0
        self.requests_made = 0

    async def _wait_turn(self) -> None:
        gap = time.monotonic() - self._last_request
        if gap < self.delay:
            await asyncio.sleep(self.delay - gap)
        self._last_request = time.monotonic()

    async def get(self, url: str) -> httpx.Response | None:
        for attempt in range(self.max_retries + 1):
            await self._wait_turn()
            self.requests_made += 1
            try:
                resp = await self.client.get(url, headers={"User-Agent": self.user_agent}, follow_redirects=True)
            except httpx.TransportError as exc:
                log.warning("network error on %s: %s", url, exc)
                await asyncio.sleep(min(2**attempt, 30))
                continue
            if resp.status_code in RETRY_STATUSES:
                retry_after = resp.headers.get("Retry-After", "")
                wait = float(retry_after) if retry_after.isdigit() else 2**attempt * 2
                log.warning("%s on %s, waiting %.0fs", resp.status_code, url, wait)
                await asyncio.sleep(min(wait, 60))
                continue
            return resp
        return None

    async def load_robots(self, any_url: str) -> None:
        parts = urlparse(any_url)
        robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
        rp = RobotFileParser()
        resp = await self.get(robots_url)
        if resp is not None and resp.status_code == 200:
            rp.parse(resp.text.splitlines())
            crawl_delay = rp.crawl_delay(self.user_agent)
            if crawl_delay:
                self.delay = max(self.delay, float(crawl_delay))
        else:
            rp.parse([])  # no robots.txt means everything is allowed
        self.robots = rp

    def allowed(self, url: str) -> bool:
        return self.robots is None or self.robots.can_fetch(self.user_agent, url)

    async def fetch_sitemap(self, sitemap_url: str) -> list[SitemapEntry]:
        resp = await self.get(sitemap_url)
        if resp is None or resp.status_code != 200:
            raise RuntimeError(f"Could not read sitemap {sitemap_url}")
        entries, children = parse_sitemap(resp.text)
        for child in children:  # a sitemap index points to more sitemaps
            entries.extend(await self.fetch_sitemap(child))
        return entries

    async def fetch_article(self, entry: SitemapEntry) -> Article | None:
        if not self.allowed(entry.url):
            log.info("robots.txt disallows %s", entry.url)
            return None
        resp = await self.get(entry.url)
        if resp is None or resp.status_code != 200:
            log.warning("skipped %s (status %s)", entry.url, getattr(resp, "status_code", "none"))
            return None
        return parse_article_html(resp.text, entry.url, entry.lastmod)
