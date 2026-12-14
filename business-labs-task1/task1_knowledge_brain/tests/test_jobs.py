"""Crawler and refresh tests against a fake help center (no internet needed)."""

import asyncio
from pathlib import Path

import httpx

from brain.jobs import daily_refresh, full_crawl
from brain.store import Store

FIXTURES = Path(__file__).parent / "fixtures"
SITEMAP = "https://help.example.com/support/sitemap.xml"


class FakeSite:
    def __init__(self) -> None:
        self.sitemap = (FIXTURES / "sitemap.xml").read_text()
        self.requested: list[str] = []
        self.fail_once = {"/support/solutions/articles/111-refunds"}

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requested.append(path)
        if path == "/robots.txt":
            return httpx.Response(200, text=(FIXTURES / "robots.txt").read_text())
        if path == "/support/sitemap.xml":
            return httpx.Response(200, text=self.sitemap)
        if path in self.fail_once:  # server hiccup: the crawler must retry
            self.fail_once.discard(path)
            return httpx.Response(503, headers={"Retry-After": "0"})
        if path.startswith("/support/solutions/articles/111"):
            return httpx.Response(200, text=(FIXTURES / "article_111.html").read_text())
        if path.startswith("/support/solutions/articles/222"):
            return httpx.Response(200, text=(FIXTURES / "article_222.html").read_text())
        return httpx.Response(404)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler))


def test_crawl_respects_robots_retries_and_resumes(tmp_path: Path) -> None:
    site = FakeSite()
    store = Store(tmp_path)

    stats = asyncio.run(full_crawl(store, SITEMAP, delay=0, client=site.client()))
    assert stats["fetched"] == 1
    assert set(store.articles) == {"111"}  # 222 is disallowed by robots.txt
    assert not any(p.startswith("/support/solutions/articles/222") for p in site.requested)
    assert site.requested.count("/support/solutions/articles/111-refunds") == 2  # 503 then retry

    # Second run (as if the first had stopped halfway): nothing new to fetch.
    site.requested.clear()
    stats = asyncio.run(full_crawl(Store(tmp_path), SITEMAP, delay=0, client=site.client()))
    assert stats["fetched"] == 0
    assert not any("/articles/111" in p for p in site.requested)


def test_refresh_removes_deleted_pages_and_refetches_updated(tmp_path: Path) -> None:
    site = FakeSite()
    store = Store(tmp_path)
    asyncio.run(full_crawl(store, SITEMAP, delay=0, client=site.client()))

    # Pretend an old article we stored is no longer in the sitemap.
    store.articles["999"] = store.articles["111"].__class__(id="999", url="u", title="Old", body="old", lastmod="x")
    # And article 111 got a new lastmod.
    site.sitemap = site.sitemap.replace("2026-12-01T10:00:00+05:30</lastmod></url>\n  <url><loc>https://help.example.com/support/solutions/articles/222",
                                        "2026-12-09T10:00:00+05:30</lastmod></url>\n  <url><loc>https://help.example.com/support/solutions/articles/222")
    stats = asyncio.run(daily_refresh(store, SITEMAP, delay=0, client=site.client()))

    assert stats["removed"] == 1 and "999" not in store.articles
    assert stats["updated"] == 1
    assert store.articles["111"].lastmod == "2026-12-09T10:00:00+05:30"
    # saved to disk too
    assert "999" not in Store(tmp_path).articles
