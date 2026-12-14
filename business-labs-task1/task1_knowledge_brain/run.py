"""One entry point for everything.

    python run.py                      start the chat + API on http://127.0.0.1:8000
    python run.py crawl --limit 100    polite first read of the help center (first 100 articles)
    python run.py refresh              daily job: fetch only added/updated pages, drop removed ones
    python run.py ask "question"       ask from the terminal
    python run.py describe-images      describe screenshots with Claude (needs ANTHROPIC_API_KEY)
    python run.py eval                 run the 25 eval questions and write evals/results.md
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SNAPSHOT = ROOT / "snapshot" / "snapshot_articles.json"


def ensure_data() -> None:
    """First run with no crawl yet: start from the small shipped snapshot so the chat works at once."""
    DATA.mkdir(exist_ok=True)
    if not (DATA / "articles.json").exists():
        shutil.copy(SNAPSHOT, DATA / "articles.json")
        print("No crawled data yet, loaded the 18-article snapshot. Run `python run.py crawl` for live data.")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    parser = argparse.ArgumentParser(description="Knowledge Brain")
    sub = parser.add_subparsers(dest="cmd")

    serve = sub.add_parser("serve")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)

    crawl = sub.add_parser("crawl")
    crawl.add_argument("--limit", type=int, default=100, help="how many articles (0 = all)")
    crawl.add_argument("--delay", type=float, default=1.5, help="seconds between requests")

    refresh = sub.add_parser("refresh")
    refresh.add_argument("--max-new", type=int, default=None, help="cap on new pages per run")
    refresh.add_argument("--delay", type=float, default=1.5)

    ask = sub.add_parser("ask")
    ask.add_argument("question")

    desc = sub.add_parser("describe-images")
    desc.add_argument("--limit", type=int, default=20)

    sub.add_parser("eval")

    args = parser.parse_args()
    cmd = args.cmd or "serve"
    ensure_data()

    from brain.store import Store

    if cmd == "serve":
        import uvicorn

        from brain.api import create_app

        print(f"Open http://{getattr(args, 'host', '127.0.0.1')}:{getattr(args, 'port', 8000)}  (API docs at /docs)")
        uvicorn.run(create_app(DATA), host=getattr(args, "host", "127.0.0.1"), port=getattr(args, "port", 8000))

    elif cmd == "crawl":
        from brain.jobs import full_crawl

        stats = asyncio.run(full_crawl(Store(DATA), limit=args.limit or None, delay=args.delay))
        print(json.dumps(stats, indent=2))

    elif cmd == "refresh":
        from brain.jobs import daily_refresh

        stats = asyncio.run(daily_refresh(Store(DATA), max_new=args.max_new, delay=args.delay))
        print(json.dumps(stats, indent=2))

    elif cmd == "ask":
        from brain.answer import Answerer

        answer = asyncio.run(Answerer(Store(DATA)).ask(args.question))
        print(json.dumps(answer.to_dict(), indent=2, ensure_ascii=False))

    elif cmd == "describe-images":
        asyncio.run(_describe_images(Store(DATA), args.limit))

    elif cmd == "eval":
        from evals.run_evals import run

        run(DATA)


async def _describe_images(store, limit: int) -> None:  # type: ignore[no-untyped-def]
    from brain.claude import claude_enabled, describe_image

    if not claude_enabled():
        print("Set ANTHROPIC_API_KEY first.")
        return
    done = 0
    for article in store.articles.values():
        for image in article.images:
            if done >= limit:
                break
            if image.src and not image.description:
                image.description = await describe_image(image.src, article.title)
                done += 1
                print(f"{article.title}: {image.description}")
    store.save_articles()


if __name__ == "__main__":
    main()
