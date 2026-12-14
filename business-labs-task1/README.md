# Knowledge Brain (Business Labs, Task 1)

A small help-center assistant for the Brilliant Directories support site. It crawls the help center politely,
keeps its own copy of the articles (text and screenshots), answers questions with links to the source articles,
says "I don't know" when the help center doesn't cover a question, and sends those questions to a human expert
whose answer is then added to its memory.

**Scope:** this repo covers **Task 1 only**. Tasks 2 and 3 and the video were not built. See [DESIGN.md](DESIGN.md) for why.

## Run it (Windows, macOS or Linux, Python 3.10+)

```bash
cd task1_knowledge_brain
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:8000 and ask a question. On Windows you can also double-click `start.bat`.

The first run loads an 18-article starter snapshot so the chat works at once. To read the live help center:

```bash
python run.py crawl --limit 100     # first 100 articles, 1 request every 1.5 s, obeys robots.txt, resumable
python run.py refresh               # daily job: compares the sitemap, fetches only added/updated articles, drops removed ones
python run.py ask "How do I refund a member?"
python run.py eval                  # runs 25 test questions, writes evals/results.md
python -m pytest -q                 # 9 tests
```

Optional: set `ANTHROPIC_API_KEY` and answers are written by Claude from the retrieved
passages; `python run.py describe-images` also writes descriptions of screenshots. Without a key, everything works
in a free "extractive" mode that quotes the best-matching sentences.

## API

| Method | Path | What it does |
|---|---|---|
| POST | `/ask` | `{"question": "..."}` → answer, source URLs, related screenshots, or "I don't know" |
| GET | `/expert-tasks` | questions waiting for a human expert |
| POST | `/expert-tasks/{id}/answer` | expert's answer; it is added to the index straight away |
| GET | `/articles?q=` · `/articles/{id}` | browse stored articles |
| GET | `/health` | article count and open expert tasks |

Interactive docs: http://127.0.0.1:8000/docs

## Honest notes

- The build machine could not reach the help-center site, so the **live crawl was not run there**. The crawler and
  refresh job are tested against a fake site in `tests/test_jobs.py`. The HTML selectors may need a small fix on first live run.
- The starter snapshot text is paraphrased, not word-for-word (see `task1_knowledge_brain/snapshot/README.md`).
- Claude mode was not evaluated (no API key on the build machine). Eval numbers in [EVALS.md](EVALS.md) are for the free mode only.
- Built with an AI coding assistant; see [AI_LOG.md](AI_LOG.md). [EXPLAIN.md](EXPLAIN.md) walks through every file.
