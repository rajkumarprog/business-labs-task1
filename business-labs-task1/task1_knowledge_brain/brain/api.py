"""The HTTP API. Tasks 2 and 3 would call these endpoints. Full docs: open /docs when running."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .answer import Answerer
from .store import Store

STATIC = Path(__file__).parent / "static"
DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data"


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000, examples=["How do I refund a member?"])


class Source(BaseModel):
    id: str
    title: str
    url: str


class AskResponse(BaseModel):
    question: str
    known: bool = Field(description="False means the brain did not find an answer and asked a human expert")
    answer: str
    sources: list[Source]
    images: list[dict[str, str]]
    mode: str = Field(description="extractive, claude or none")
    top_score: float
    coverage: float = Field(description="share of the question's important words found in the top article")
    expert_task_id: str | None


class ExpertAnswer(BaseModel):
    answer: str = Field(..., min_length=3, max_length=5000)
    expert_name: str = Field("expert", max_length=100)


def create_app(data_dir: Path | None = None) -> FastAPI:
    store = Store(data_dir or Path(os.getenv("BRAIN_DATA_DIR", DEFAULT_DATA)))
    answerer = Answerer(store)
    app = FastAPI(
        title="Knowledge Brain API",
        version="0.1.0",
        description="Ask questions about the Brilliant Directories help center. Answers come with source articles.",
    )

    @app.get("/", include_in_schema=False)
    async def chat_page() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        open_tasks = sum(1 for t in store.tasks if t["status"] == "open")
        return {"status": "ok", "articles": len(store.articles), "expert_tasks_open": open_tasks}

    @app.post("/ask", response_model=AskResponse)
    async def ask(req: AskRequest) -> dict[str, Any]:
        return (await answerer.ask(req.question)).to_dict()

    @app.get("/articles")
    async def list_articles(q: str | None = None) -> list[dict[str, str]]:
        items = [
            {"id": a.id, "title": a.title, "url": a.url, "lastmod": a.lastmod, "source": a.source}
            for a in store.articles.values()
        ]
        if q:
            items = [i for i in items if q.lower() in i["title"].lower()]
        return sorted(items, key=lambda i: i["title"])

    @app.get("/articles/{article_id}")
    async def get_article(article_id: str) -> dict[str, Any]:
        article = store.articles.get(article_id)
        if article is None:
            raise HTTPException(404, "No article with that id")
        return article.to_dict()

    @app.get("/expert-tasks")
    async def expert_tasks(status: str | None = "open") -> list[dict[str, Any]]:
        return [t for t in store.tasks if status in (None, "all") or t["status"] == status]

    @app.post("/expert-tasks/{task_id}/answer")
    async def answer_task(task_id: str, body: ExpertAnswer) -> dict[str, Any]:
        try:
            article = store.answer_task(task_id, body.answer, body.expert_name)
        except KeyError:
            raise HTTPException(404, "No expert task with that id") from None
        answerer.rebuild()  # the expert's answer is searchable from now on
        return {"status": "answered", "stored_as": article.id}

    return app
