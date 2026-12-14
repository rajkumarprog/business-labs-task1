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


# Task 2: Inbox Agent (`task2_inbox_agent/`)

Read in this order.

## `src/types.ts`
The data shapes: `Email`, `Classification`, `BrainAnswer`, `Draft`, `Outcome`. `INTENTS` lists the 11 kinds of email.
`AUTONOMY_ELIGIBLE` is the short list of kinds that may ever be sent without a human (how_to, account_access).
*Reviewer question:* "Why can't refunds be automatic?" → money and anger cost the most when wrong; a human always decides.

## `src/classify.ts`
Keyword rules with weights. Each kind of email gets a score; the highest wins. Rules for refund and complaint come
first, so they win ties. Also adds flags: prompt injection, legal/privacy, very long, unclear.
*Reviewer question:* "Why not Claude for this?" → free, instant, and I can explain each decision; Claude is the next step once there are evals with a key.

## `src/brain.ts`
Calls Task 1's `POST /ask` with the email's question sentence. 8-second timeout, one retry, checks the response shape.
If the Brain is down it returns `status: "unreachable"` instead of crashing.

## `src/draft.ts`
Builds the reply: greeting, an opener per kind of email, the Brain's answer and source link (for how-to, login, billing),
then the sign-off. Uses the learned greeting and sign-off if there are any. With `ANTHROPIC_API_KEY` it asks Claude
instead, with `prompts/draft_v1.md`, and falls back to the template if Claude fails.

## `src/learn.ts`
The core of Task 2.
- `similarity()` = word-level edit distance turned into 0–1.
- `outcomeKind()` = unchanged (≥ 0.98), light edit (≥ 0.8), heavy edit, or human-written.
- `recordOutcome()` stores what happened, keeps the last 5 real replies as examples, and learns a greeting or
  sign-off when the human used the same new one twice in a row. `forget()` undoes the last learned change.
- `autonomyFor()` decides if a draft may go out alone: eligible kind, no flags, the Brain knew, 20 unchanged in a
  row, and not a spot-check turn (every 5th).
*Reviewer question:* "How does it lose its freedom?" → any edit resets the streak; a corrected spot check does too.

## `src/agent.ts`
Ties it together. `process()` = classify → ask Brain → draft → autonomy check (auto-sends if allowed).
`humanSend()` = record what the human sent. `stats()` = numbers for the screen. State is saved to `data/state.json`.

## `src/server.ts` and `public/index.html`
A small web server (Node's built-in `http`) on port 8100 and one page: inbox on the left, email + draft on the right,
Send / Write my own buttons, and a Learning stats page with an Undo button.

## `src/evals.ts` and `test/agent.test.ts`
`npm run eval` runs the 4 checks in EVALS.md and writes `evals/results.md`. `npm test` runs 6 tests: classification,
injection flags, similarity, autonomy rules, learning + undo, and Brain-down behaviour.

## `data/emails.json`
The 50 test emails, each with the right kind (`label`) and, for how-to emails, the help article that answers it.


# Task 3: Meeting to Scope of Work (`task3_scope_agents/`)

## `scope/models.py`
The objects the agents pass to each other: `Requirement` (what the client asked, in their words), `ProductCheck`
(setting or custom, with the help article), `Task` (hours), `Scope` (everything for one version), `ChangeReport`.

## `scope/catalogue.py`
19 common features of a directory website. Each has words that reveal it, custom hours, config hours (if the
product has a setting), and the question to ask the Knowledge Brain. `VAGUE` holds loose words and the question to ask about each.
*Reviewer question:* "What if the client asks for something not in the list?" → it is missed. That is the known weakness; the fix is a Claude-based listener.

## `scope/agents.py`
One function per agent:
- `chunk_transcript` splits long transcripts into overlapping windows.
- `listen` reads only client lines, clause by clause, finds features, handles "maybe later" and "drop the…".
- `clarify` writes questions for vague words, missing budget or launch date, import files and languages.
- `check_product` calls Task 1's `POST /ask`; it trusts a "yes" only if the article title matches the feature.
- `estimate` turns requests into tasks with hours, adds testing and project calls, and moves "later" items out of scope.
- `review` adds 20% contingency on custom work and writes warnings.
- `compare` produces the change report between two versions.

## `scope/pipeline.py`
`build_scope` runs the team. `run` writes, for each meeting in order: `scope_vN.md`, `proposal_vN_DRAFT.md` and
(from meeting 2 on) `changes_vN.md`. `approve` is the only thing that writes `proposal_vN_FOR_CLIENT.md`.

## `scope/web.py`
The review screen on port 8200: list of projects; for each, the change report, scope and draft, plus an Approve button.

## `run.py`, `evals/run_evals.py`, `tests/test_scope.py`, `transcripts/`
One entry point (`python run.py`), the 41 eval cases in EVALS.md, 8 tests that use a fake Knowledge Brain, and the 3 written meeting transcripts.
