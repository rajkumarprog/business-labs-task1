"""Very small JSON-file storage. Easy to read, easy to debug, no database to install."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Article


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _atomic_write(path: Path, data: Any) -> None:
    """Write to a temp file first, then swap it in, so a crash never leaves half a file."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class Store:
    def __init__(self, data_dir: Path) -> None:
        self.dir = data_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.articles_path = self.dir / "articles.json"
        self.tasks_path = self.dir / "expert_tasks.json"
        self.log_path = self.dir / "refresh_log.json"
        self.articles: dict[str, Article] = {}
        self.tasks: list[dict[str, Any]] = []
        self.load()

    # ---------- articles ----------
    def load(self) -> None:
        if self.articles_path.exists():
            raw = json.loads(self.articles_path.read_text(encoding="utf-8"))
            self.articles = {a["id"]: Article.from_dict(a) for a in raw}
        if self.tasks_path.exists():
            self.tasks = json.loads(self.tasks_path.read_text(encoding="utf-8"))

    def save_articles(self) -> None:
        _atomic_write(self.articles_path, [a.to_dict() for a in self.articles.values()])

    def upsert(self, article: Article) -> None:
        self.articles[article.id] = article

    def remove(self, article_id: str) -> bool:
        return self.articles.pop(article_id, None) is not None

    def help_center_lastmods(self) -> dict[str, str]:
        """lastmod of every article that came from the help center (not expert notes)."""
        return {a.id: a.lastmod for a in self.articles.values() if a.source != "expert"}

    # ---------- expert tasks (human-in-the-loop) ----------
    def save_tasks(self) -> None:
        _atomic_write(self.tasks_path, self.tasks)

    def add_task(self, question: str) -> dict[str, Any]:
        # If the same question is already waiting, don't create a duplicate.
        for task in self.tasks:
            if task["status"] == "open" and task["question"].strip().lower() == question.strip().lower():
                return task
        task = {
            "id": uuid.uuid4().hex[:8],
            "question": question,
            "status": "open",
            "created_at": now_iso(),
            "answer": None,
            "answered_by": None,
            "answered_at": None,
        }
        self.tasks.append(task)
        self.save_tasks()
        return task

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        return next((t for t in self.tasks if t["id"] == task_id), None)

    def answer_task(self, task_id: str, answer: str, expert: str) -> Article:
        """Save the expert's answer and turn it into a searchable 'article'."""
        task = self.get_task(task_id)
        if task is None:
            raise KeyError(task_id)
        task.update(status="answered", answer=answer, answered_by=expert, answered_at=now_iso())
        article = Article(
            id=f"expert-{task_id}",
            url=f"expert://tasks/{task_id}",
            title=f"Expert answer: {task['question']}",
            body=f"Question: {task['question']}\nAnswer: {answer}",
            breadcrumb=["Expert answers"],
            fetched_at=now_iso(),
            source="expert",
        )
        self.upsert(article)
        self.save_articles()
        self.save_tasks()
        return article

    # ---------- refresh log ----------
    def append_log(self, entry: dict[str, Any]) -> None:
        log: list[dict[str, Any]] = []
        if self.log_path.exists():
            log = json.loads(self.log_path.read_text(encoding="utf-8"))
        log.append(entry)
        _atomic_write(self.log_path, log[-100:])
