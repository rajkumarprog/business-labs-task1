"""The two background jobs: the first full read, and the daily refresh."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from .crawler import PoliteCrawler
from .sitemap import SitemapEntry, diff_sitemap
from .store import Store, now_iso

log = logging.getLogger("brain.jobs")

SITEMAP_URL = "https://support.brilliantdirectories.com/support/sitemap.xml"


async def _fetch_into_store(crawler: PoliteCrawler, store: Store, entries: list[SitemapEntry]) -> int:
    saved = 0
    for i, entry in enumerate(entries, 1):
        article = await crawler.fetch_article(entry)
        if article is None:
            continue
        store.upsert(article)
        store.save_articles()  # save every time: if we stop here, we resume here
        saved += 1
        log.info("[%d/%d] %s", i, len(entries), article.title)
    return saved


async def full_crawl(
    store: Store,
    sitemap_url: str = SITEMAP_URL,
    limit: int | None = None,
    delay: float = 1.5,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Read the help center once. Skips articles we already have at the same lastmod (resume)."""
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=30)
    try:
        crawler = PoliteCrawler(client, delay=delay)
        await crawler.load_robots(sitemap_url)
        entries = await crawler.fetch_sitemap(sitemap_url)
        if limit:
            entries = entries[:limit]
        known = store.help_center_lastmods()
        todo = [e for e in entries if known.get(e.article_id) != e.lastmod or not e.lastmod]
        saved = await _fetch_into_store(crawler, store, todo)
        stats = {
            "job": "crawl",
            "at": now_iso(),
            "in_scope": len(entries),
            "already_had": len(entries) - len(todo),
            "fetched": saved,
            "requests": crawler.requests_made,
        }
        store.append_log(stats)
        return stats
    finally:
        if owns_client:
            await client.aclose()


async def daily_refresh(
    store: Store,
    sitemap_url: str = SITEMAP_URL,
    max_new: int | None = None,
    delay: float = 1.5,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Check the sitemap and update only what changed.

    - removed pages are deleted, so they can never appear in answers again
    - updated pages (new lastmod) are fetched again
    - new pages are fetched (up to max_new, if given)
    """
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=30)
    try:
        crawler = PoliteCrawler(client, delay=delay)
        await crawler.load_robots(sitemap_url)
        entries = await crawler.fetch_sitemap(sitemap_url)
        diff = diff_sitemap(entries, store.help_center_lastmods())

        for article_id in diff.removed:
            store.remove(article_id)
        store.save_articles()

        added = diff.added[:max_new] if max_new is not None else diff.added
        fetched = await _fetch_into_store(crawler, store, diff.updated + added)
        stats = {
            "job": "refresh",
            "at": now_iso(),
            "added": len(added),
            "added_waiting": len(diff.added) - len(added),
            "updated": len(diff.updated),
            "removed": len(diff.removed),
            "fetched": fetched,
            "requests": crawler.requests_made,
        }
        store.append_log(stats)
        return stats
    finally:
        if owns_client:
            await client.aclose()
