"""Local search over article text and screenshot descriptions (TF-IDF, no paid service)."""

from __future__ import annotations

from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from .models import Article

CHUNK_WORDS = 120
# The product name is in almost every question, so it tells us nothing about which article fits.
PRODUCT_WORDS = {"brilliant", "directories"}


@dataclass
class Chunk:
    article_id: str
    title: str
    url: str
    text: str
    kind: str = "text"  # "text" or "image"
    image_src: str = ""


@dataclass
class Hit:
    chunk: Chunk
    score: float


def _split_words(text: str, size: int = CHUNK_WORDS) -> list[str]:
    """Split a long article into pieces of about `size` words, keeping paragraphs together."""
    pieces: list[str] = []
    current: list[str] = []
    for para in text.split("\n"):
        words = para.split()
        if current and len(current) + len(words) > size:
            pieces.append(" ".join(current))
            current = []
        current.extend(words)
    if current:
        pieces.append(" ".join(current))
    return pieces


def build_chunks(articles: list[Article]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for art in articles:
        for piece in _split_words(art.body):
            chunks.append(Chunk(art.id, art.title, art.url, piece))
        for img in art.images:
            text = img.search_text()
            if text:
                chunks.append(Chunk(art.id, art.title, art.url, f"Screenshot: {text}", "image", img.src))
    return chunks


class SearchIndex:
    def __init__(self, articles: list[Article]) -> None:
        self.chunks = build_chunks(articles)
        self.vectorizer: TfidfVectorizer | None = None
        if self.chunks:
            self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
            # The title is added to every chunk so a chunk "knows" which article it is from.
            self.matrix = self.vectorizer.fit_transform([f"{c.title} {c.title} {c.text}" for c in self.chunks])

    def search(self, query: str, k: int = 5) -> list[Hit]:
        if self.vectorizer is None:
            return []
        scores = linear_kernel(self.vectorizer.transform([query]), self.matrix).ravel()
        order = scores.argsort()[::-1][:k]
        return [Hit(self.chunks[i], float(scores[i])) for i in order if scores[i] > 0]

    def _terms(self, text: str) -> set[str]:
        assert self.vectorizer is not None
        analyze = self.vectorizer.build_analyzer()
        return {t for t in analyze(text) if " " not in t and t not in PRODUCT_WORDS}

    def coverage(self, query: str, article_text: str) -> float:
        """How much of the question's *important* wording the article actually contains (0 to 1).

        Each question word is weighted by how rare it is in the help center (IDF).
        A word the help center never uses (e.g. "bitcoin") gets the highest weight,
        so a question about something the help center never mentions scores low,
        even if common words like "member" or "payment" match.
        """
        if self.vectorizer is None:
            return 0.0
        idf = {t: self.vectorizer.idf_[i] for t, i in self.vectorizer.vocabulary_.items() if " " not in t}
        unknown_weight = max(idf.values())
        q_terms = self._terms(query)
        if not q_terms:
            return 0.0
        found = self._terms(article_text)
        total = sum(idf.get(t, unknown_weight) for t in q_terms)
        return sum(idf.get(t, unknown_weight) for t in q_terms if t in found) / total
