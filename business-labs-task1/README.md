# AI Tech Consultant (Business Labs): all three tasks

A small help-center assistant for the Brilliant Directories support site. It crawls the help center politely,
keeps its own copy of the articles (text and screenshots), answers questions with links to the source articles,
says "I don't know" when the help center doesn't cover a question, and sends those questions to a human expert
whose answer is then added to its memory.

**Scope:** **Task 1 Knowledge Brain** (Python), **Task 2 Inbox Agent** (TypeScript) and **Task 3 Meeting to Scope of Work** (Python).
Tasks 2 and 3 use Task 1 only through its HTTP API. The demo video was not made. See [DESIGN.md](DESIGN.md).

## Run everything with one command (Windows)

Double-click `start.bat`. It opens three windows: Knowledge Brain on http://127.0.0.1:8000, Scope agents on
http://127.0.0.1:8200 and Inbox Agent on http://127.0.0.1:8100. Needs Python 3.10+ and Node.js 20+.

## Task 2: Inbox Agent

Reads customer emails, works out what each wants, gets the facts from the Knowledge Brain's `POST /ask` API, and
drafts a reply a human can send in one click. It learns the team's greeting and sign-off from what humans actually
send, keeps their real replies as examples, and lets low-risk emails (how-to, login help) go out alone only after
20 drafts in a row were sent unchanged, with a human spot check on every 5th auto reply.

```bash
cd task2_inbox_agent
npm install
npm start          # http://127.0.0.1:8100 — click "Load 50 sample emails"
npm test           # 6 tests
npm run eval       # needs the Knowledge Brain running; writes task2_inbox_agent/evals/results.md
```

Optional: set `ANTHROPIC_API_KEY` and drafts are written by Claude (`CLAUDE_MODEL`, default `claude-sonnet-5-5`)
from the same facts, using `prompts/draft_v1.md`. Without a key it uses free reply templates.

## Task 3: Meeting to Scope of Work

A team of small agents reads client meeting transcripts and writes an internal scope of work, a task list with hours,
and a client proposal. A "product expert" agent asks the Knowledge Brain whether each request is already a product
setting (a few hours of configuration instead of days of code). A follow-up meeting produces a new version and a
change report: what is new (quote extra), removed and changed. Nothing goes to the client until a human approves.

```bash
cd task3_scope_agents
pip install -r requirements.txt
python run.py                                   # runs the 2 sample projects, review screen on http://127.0.0.1:8200
python run.py scope my-client meeting1.txt meeting2.txt
python run.py approve my-client --by "Your name"
python run.py eval                              # needs the Knowledge Brain running
python -m pytest -q                             # 8 tests
```

The 3 transcripts in `transcripts/` are written role-plays, not recordings of real meetings.

## Task 1: Knowledge Brain

### Run it (Windows, macOS or Linux, Python 3.10+)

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

### API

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
- Claude mode was not evaluated for either task (no API key on the build machine). Eval numbers in [EVALS.md](EVALS.md) are for the free modes only.
- Task 2's learning test uses a simulated human, not real support staff.
- Task 3's transcripts were written, not recorded with a friend as the brief asks, and its rules were tuned on those same transcripts.
- Built with an AI coding assistant; see [AI_LOG.md](AI_LOG.md). [EXPLAIN.md](EXPLAIN.md) walks through every file.
