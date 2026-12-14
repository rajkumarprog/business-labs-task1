# Study guide: what every file does

Read in this order. Each section says what the file does, the key idea, and a question a reviewer may ask.

## The big picture

1. **Get the articles** (`sitemap.py`, `crawler.py`, `parser.py`, `jobs.py`).
2. **Keep them** (`models.py`, `store.py`).
3. **Find the right passage** (`search.py`).
4. **Decide and answer** (`answer.py`, `claude.py`, `prompts/`).
5. **Serve it** (`api.py`, `static/index.html`, `run.py`).
6. **Prove it works** (`tests/`, `evals/`).

## `task1_knowledge_brain/run.py`
The one command. `python run.py` starts the web server; `crawl`, `refresh`, `ask`, `describe-images` and `eval`
run the other jobs. On first run it copies the snapshot into `data/` so the chat has something to answer from.
*Reviewer question:* "How do I schedule the daily refresh?" → cron on Linux or Task Scheduler on Windows running `python run.py refresh`.

## `brain/models.py`
Two data shapes. `Article` = one help page (id, url, title, body text, folder path, screenshots, `lastmod`, and
`source`: crawl, snapshot or expert). `ImageInfo` = one screenshot (URL, alt text, nearby text, optional AI description).

## `brain/store.py`
Saves everything as JSON files in `data/`: `articles.json`, `expert_tasks.json`, `refresh_log.json`. It writes to a
temp file first, then renames it, so a crash never leaves a half-written file. It also creates expert tasks and turns
an expert's answer into a new `Article` with id `expert-<task id>`.
*Reviewer question:* "Why not a database?" → fine for a few hundred articles; SQLite is the next step.

## `brain/sitemap.py`
Reads the sitemap XML (also handles a sitemap that points to other sitemaps), keeps only article URLs, and
`diff_sitemap` compares it with what we have: **added** (new id), **updated** (`lastmod` changed), **removed** (gone from sitemap).

## `brain/crawler.py`
The polite HTTP client. Rules: read robots.txt and skip disallowed pages; one request at a time with a 1.5 s gap
(or robots' crawl delay if longer); on 429/500/502/503/504 wait and retry (respects `Retry-After`), up to 3 times;
a clear User-Agent. Counts its requests so jobs can log them.
*Reviewer question:* "What if the site rate-limits you?" → 429 triggers backoff and retry.

## `brain/parser.py`
Turns one article's HTML into an `Article`: title, body text (scripts removed), folder breadcrumb, and screenshots
inside the body with their alt text and the sentence before them. Skips tracking pixels and logos.
*Weak spot:* the CSS selectors were not tested on the live site.

## `brain/jobs.py`
- `full_crawl`: read sitemap → for each article (up to `--limit`) skip it if we already have the same `lastmod`
  (that is what makes it **resumable**), else fetch, parse, save.
- `daily_refresh`: sitemap diff → delete removed, fetch updated and added (capped by `--max-new`), log counts.

## `brain/search.py`
Splits articles into ~120-word chunks (plus one small chunk per screenshot caption) and builds a **TF-IDF** index
with scikit-learn. TF-IDF scores a word higher when it is frequent in a chunk but rare across all chunks.
`search()` returns the best chunks with a 0–1 score. `coverage()` measures how much of the question's
important (rare) wording the top article contains; a word the help center never uses counts as very important.
*Reviewer question:* "Why not embeddings?" → free, offline, fast; the trade-off is synonyms (see EVALS.md).

## `brain/answer.py`
The brain. For a question: search → if no hit, or score < 0.12, or coverage < 0.5 → "I don't know" and create
an expert task. Otherwise: if Claude is on, ask Claude to answer only from the passages (falls back to extractive
on any error); if not, pick up to 4 sentences that share the most words with the question. Returns up to 3 source
links and up to 3 screenshots from the top article. Thresholds can be changed with `BRAIN_THRESHOLD` and `BRAIN_MIN_COVERAGE`.

## `brain/claude.py` and `brain/prompts/`
Optional. Only used when `ANTHROPIC_API_KEY` is set (`BRAIN_USE_CLAUDE=0` turns it off). Model `claude-opus-5-5`,
effort `medium`, with Anthropic's server-side fallback turned on so a refused request is retried on another model.
If the model still refuses, it returns nothing and the code falls back. Prompts live in versioned files
(`answer_v1.md`, `describe_image_v1.md`) so they can be changed without touching code.

## `brain/api.py`
FastAPI app: `/ask`, `/articles`, `/expert-tasks`, `/expert-tasks/{id}/answer`, `/health`, and the chat page at `/`.
Input is validated (question 3–1000 characters), wrong ids give 404. After an expert answers, the index is rebuilt.

## `brain/static/index.html`
The chat page, plain HTML and JavaScript (no framework). Shows the answer, source links, screenshots, and a panel
of questions waiting for an expert with a box to answer them.

## `snapshot/`
18 real article ids and URLs with paraphrased text, so the app works before the first crawl. See its README.

## `tests/`
- `test_parser_and_sitemap.py`: parsing, sitemap reading, diffing.
- `test_jobs.py`: a fake website (httpx `MockTransport`) proves robots.txt is obeyed, a 503 is retried, a second
  crawl fetches nothing (resume), and refresh handles added/updated/removed.
- `test_api.py`: a refund question returns the refunds article; an unknown question becomes an expert task, the
  expert answers, and the same question is then answered from the expert's article.

## `evals/`
`questions.json` (25 questions with the expected article, or none), `run_evals.py` (runs them, writes
`results.md`). Current result: 19/20 answerable right, 5/5 unanswerable refused. See EVALS.md.

## Words to know
- **Sitemap / lastmod:** the site's list of pages and when each last changed.
- **robots.txt:** the site's rules for crawlers.
- **TF-IDF:** word-importance scoring used for search.
- **Extractive answer:** quoting sentences from the source instead of generating new text.
- **Human-in-the-loop:** a person answers what the bot can't, and the bot learns from it.
