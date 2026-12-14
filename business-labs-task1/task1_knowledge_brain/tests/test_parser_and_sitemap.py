from pathlib import Path

from brain.parser import parse_article_html
from brain.sitemap import diff_sitemap, parse_sitemap

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_sitemap_keeps_only_articles() -> None:
    entries, children = parse_sitemap((FIXTURES / "sitemap.xml").read_text())
    assert children == []
    assert [e.article_id for e in entries] == ["111", "222"]
    assert entries[0].lastmod == "2026-12-01T10:00:00+05:30"


def test_diff_finds_added_updated_removed() -> None:
    entries, _ = parse_sitemap((FIXTURES / "sitemap.xml").read_text())
    known = {"111": "2026-11-01T00:00:00+05:30", "999": "2026-01-01T00:00:00+05:30"}
    diff = diff_sitemap(entries, known)
    assert [e.article_id for e in diff.added] == ["222"]
    assert [e.article_id for e in diff.updated] == ["111"]
    assert diff.removed == ["999"]


def test_parse_article_reads_title_text_breadcrumb_and_images() -> None:
    html = (FIXTURES / "article_111.html").read_text()
    art = parse_article_html(html, "https://help.example.com/support/solutions/articles/111-refunds", "x")
    assert art.id == "111"
    assert art.title == "How Refunds work"
    assert "Refund Payment" in art.body
    assert "tracking" not in art.body  # scripts are removed
    assert art.breadcrumb == ["Finance", "General Billing"]
    # the decoration banner is skipped, the real screenshot is kept with its alt and step text
    assert len(art.images) == 1
    img = art.images[0]
    assert img.src == "https://help.example.com/img/refund.png"
    assert img.alt == "Refund Payment button"
    assert "Refund Payment" in img.context
