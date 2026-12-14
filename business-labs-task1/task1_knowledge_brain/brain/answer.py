"""Turn a question into an answer with sources, or an honest "I don't know"."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from .claude import ask_claude, claude_enabled, load_prompt
from .search import Hit, SearchIndex
from .store import Store

log = logging.getLogger("brain.answer")

# Two checks decide "I know" vs "I don't know". Both were picked from the eval run (see EVALS.md).
THRESHOLD = float(os.getenv("BRAIN_THRESHOLD", "0.12"))  # minimum search score
MIN_COVERAGE = float(os.getenv("BRAIN_MIN_COVERAGE", "0.5"))  # share of important question words found
DONT_KNOW = (
    "I couldn't find this in the help center, so I won't guess. "
    "I've passed your question to a human expert, and their answer will be added to my memory."
)
STOP = set(
    "a an the is are was to of in on for and or how do does can i my we our you your it this that with "
    "what when where which who why be by at from as if not no yes there have has get".split()
)


@dataclass
class Answer:
    question: str
    known: bool
    answer: str
    sources: list[dict[str, str]] = field(default_factory=list)
    images: list[dict[str, str]] = field(default_factory=list)
    mode: str = "extractive"  # "extractive", "claude" or "none"
    top_score: float = 0.0
    coverage: float = 0.0
    expert_task_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 2}


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n", text)
    return [p.strip() for p in parts if len(p.strip()) > 20]


def extractive_answer(question: str, hits: list[Hit], max_sentences: int = 4) -> str:
    """Pick sentences from the best-matching article that share the most words with the question.

    Only the top article is used, so an answer never mixes in sentences from unrelated pages.
    The first sentence of the best chunk always gets a small bonus: help articles often answer
    the question in their opening line ("No, cancel anytime free of charge.").
    """
    q_words = _words(question)
    top_article = hits[0].chunk.article_id
    candidates: list[tuple[float, int, str]] = []
    order = 0
    for rank, hit in enumerate(hits):
        if hit.chunk.kind != "text" or hit.chunk.article_id != top_article:
            continue
        for i, sentence in enumerate(_sentences(hit.chunk.text)):
            overlap = len(q_words & _words(sentence))
            bonus = (0.5 if rank == 0 else 0) + (1.0 if rank == 0 and i == 0 else 0)
            if overlap or bonus >= 1:
                candidates.append((overlap + bonus, order, sentence))
            order += 1
    if not candidates:  # top hit was a screenshot caption: fall back to the article's own text
        candidates = [(0, i, s) for i, s in enumerate(_sentences(hits[0].chunk.text))]
    best = sorted(candidates, key=lambda c: (-c[0], c[1]))[:max_sentences]
    best.sort(key=lambda c: c[1])  # keep the article's own order so steps read correctly
    return " ".join(s for _, _, s in best)


class Answerer:
    def __init__(self, store: Store, threshold: float = THRESHOLD) -> None:
        self.store = store
        self.threshold = threshold
        self.rebuild()

    def rebuild(self) -> None:
        self.index = SearchIndex(list(self.store.articles.values()))

    def _sources(self, hits: list[Hit]) -> list[dict[str, str]]:
        seen: dict[str, dict[str, str]] = {}
        for hit in hits:
            if hit.score >= self.threshold * 0.75 and hit.chunk.article_id not in seen:
                seen[hit.chunk.article_id] = {"id": hit.chunk.article_id, "title": hit.chunk.title, "url": hit.chunk.url}
        return list(seen.values())[:3]

    def _images(self, hits: list[Hit]) -> list[dict[str, str]]:
        top_article = hits[0].chunk.article_id
        article = self.store.articles.get(top_article)
        if article is None:
            return []
        return [{"src": i.src, "caption": i.alt or i.description or i.context} for i in article.images if i.src][:3]

    async def _claude_answer(self, question: str, hits: list[Hit]) -> tuple[bool, str, list[int]] | None:
        passages = "\n\n".join(
            f"[{n}] ({h.chunk.title}) {h.chunk.text}" for n, h in enumerate(hits, 1)
        )
        user = [{"type": "text", "text": f"Passages:\n{passages}\n\nQuestion: {question}"}]
        try:
            raw = await ask_claude(load_prompt("answer_v1.md"), user)
            data = json.loads(raw[raw.find("{") : raw.rfind("}") + 1])
            return bool(data["known"]), str(data.get("answer", "")), [int(s) for s in data.get("sources", [])]
        except Exception as exc:  # any failure: fall back to the local answer, never crash the chat
            log.warning("Claude answer failed, using extractive answer: %s", exc)
            return None

    async def ask(self, question: str) -> Answer:
        question = question.strip()
        hits = self.index.search(question, k=6)
        top = hits[0].score if hits else 0.0
        coverage = 0.0
        if hits:
            best = self.store.articles[hits[0].chunk.article_id]
            text = " ".join([best.title, best.body, *(i.search_text() for i in best.images)])
            coverage = self.index.coverage(question, text)

        if not hits or top < self.threshold or coverage < MIN_COVERAGE:
            return self._dont_know(question, top, coverage)

        if claude_enabled():
            result = await self._claude_answer(question, hits)
            if result is not None:
                known, text, used = result
                if not known:
                    return self._dont_know(question, top, coverage)
                used_hits = [hits[i - 1] for i in used if 0 < i <= len(hits)] or hits[:1]
                return Answer(question, True, text, self._sources(used_hits), self._images(used_hits), "claude", top, coverage)

        text = extractive_answer(question, hits)
        return Answer(question, True, text, self._sources(hits), self._images(hits), "extractive", top, coverage)

    def _dont_know(self, question: str, top: float, coverage: float) -> Answer:
        task = self.store.add_task(question)
        return Answer(question, False, DONT_KNOW, mode="none", top_score=top, coverage=coverage, expert_task_id=task["id"])
