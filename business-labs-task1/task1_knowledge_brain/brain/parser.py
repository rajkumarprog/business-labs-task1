"""Turn one article's HTML into an Article (title, text, breadcrumb, screenshots)."""

from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .models import Article, ImageInfo
from .sitemap import article_id_from_url
from .store import now_iso

# Images that are page decoration or tracking, not part of the answer.
SKIP_IMAGE_PARTS = ("/hit", "countdownmail", "googletagmanager", "logo", "banner")
TEXT_TAGS = ["p", "li", "h1", "h2", "h3", "h4", "td", "img"]


def _title(soup: BeautifulSoup) -> str:
    og = soup.find("meta", attrs={"property": "og:title"})
    if isinstance(og, Tag) and og.get("content"):
        return str(og["content"]).strip()
    for selector in ("h1", "h2.heading", "h2"):
        node = soup.select_one(selector)
        if node and node.get_text(strip=True):
            return node.get_text(" ", strip=True)
    return soup.title.get_text(strip=True) if soup.title else ""


def _body(soup: BeautifulSoup) -> Tag:
    # Freshdesk help centers put the article in #article-body / .article-body.
    for selector in ("#article-body", ".article-body", "article"):
        node = soup.select_one(selector)
        if isinstance(node, Tag):
            return node
    return soup.body or soup


def _breadcrumb(soup: BeautifulSoup) -> list[str]:
    links = soup.select(".breadcrumb a, .breadcrumbs a, nav[aria-label='breadcrumb'] a")
    crumbs = [a.get_text(" ", strip=True) for a in links]
    return [c for c in crumbs if c and c.lower() != "solution home"]


def parse_article_html(html: str, url: str, lastmod: str = "") -> Article:
    soup = BeautifulSoup(html, "html.parser")
    body = _body(soup)
    for junk in body.select("script, style, noscript"):
        junk.decompose()

    images: list[ImageInfo] = []
    last_text = ""
    for node in body.find_all(TEXT_TAGS):
        if node.name == "img":
            src = str(node.get("src") or node.get("data-src") or "")
            if not src or any(part in src.lower() for part in SKIP_IMAGE_PARTS):
                continue
            images.append(
                ImageInfo(src=urljoin(url, src), alt=str(node.get("alt") or "").strip(), context=last_text[:300])
            )
        else:
            text = node.get_text(" ", strip=True)
            if text:
                last_text = text

    lines = [line.strip() for line in body.get_text("\n").splitlines()]
    text = "\n".join(line for line in lines if line)

    return Article(
        id=article_id_from_url(url),
        url=url,
        title=_title(soup),
        body=text,
        breadcrumb=_breadcrumb(soup),
        images=images,
        lastmod=lastmod,
        fetched_at=now_iso(),
        source="crawl",
    )
