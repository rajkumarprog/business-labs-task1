"""Read the help-center sitemap and work out what changed since last time."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

ARTICLE_PATH = "/support/solutions/articles/"


@dataclass
class SitemapEntry:
    url: str
    lastmod: str = ""

    @property
    def article_id(self) -> str:
        return article_id_from_url(self.url)


@dataclass
class SitemapDiff:
    added: list[SitemapEntry] = field(default_factory=list)
    updated: list[SitemapEntry] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)  # article ids


def article_id_from_url(url: str) -> str:
    match = re.search(r"/articles/(\d+)", url)
    return match.group(1) if match else url


def _local(tag: str) -> str:
    """'{namespace}loc' -> 'loc'"""
    return tag.rsplit("}", 1)[-1]


def parse_sitemap(xml_text: str) -> tuple[list[SitemapEntry], list[str]]:
    """Return (article entries, child sitemap URLs).

    Only article pages are kept. Category and folder pages are skipped because
    they only list links, they hold no answers.
    """
    root = ET.fromstring(xml_text)
    entries: list[SitemapEntry] = []
    children: list[str] = []
    for node in root:
        values = {_local(child.tag): (child.text or "").strip() for child in node}
        loc = values.get("loc", "")
        if not loc:
            continue
        if _local(root.tag) == "sitemapindex":
            children.append(loc)
        elif ARTICLE_PATH in loc:
            entries.append(SitemapEntry(url=loc, lastmod=values.get("lastmod", "")))
    return entries, children


def diff_sitemap(entries: list[SitemapEntry], known: dict[str, str]) -> SitemapDiff:
    """Compare today's sitemap with what we already stored (id -> lastmod)."""
    diff = SitemapDiff()
    seen: set[str] = set()
    for entry in entries:
        seen.add(entry.article_id)
        if entry.article_id not in known:
            diff.added.append(entry)
        elif entry.lastmod and entry.lastmod != known[entry.article_id]:
            diff.updated.append(entry)
    diff.removed = [aid for aid in known if aid not in seen]
    return diff
