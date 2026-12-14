"""Data shapes used everywhere in the Knowledge Brain."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ImageInfo:
    """One screenshot inside an article."""

    src: str
    alt: str = ""
    # The text just before the image in the article, usually the step it shows.
    context: str = ""
    # Filled in by Claude (vision) when `describe-images` is run with an API key.
    description: str = ""

    def search_text(self) -> str:
        return " ".join(p for p in (self.alt, self.description, self.context) if p)


@dataclass
class Article:
    """One help-center article (or one expert answer stored like an article)."""

    id: str
    url: str
    title: str
    body: str
    breadcrumb: list[str] = field(default_factory=list)
    images: list[ImageInfo] = field(default_factory=list)
    lastmod: str = ""
    fetched_at: str = ""
    # "crawl"    = fetched by our crawler
    # "snapshot" = shipped sample data (see snapshot/README.md)
    # "expert"   = an answer written by a human expert
    source: str = "crawl"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "Article":
        images = [ImageInfo(**img) for img in data.get("images", [])]
        return Article(**{**data, "images": images})
