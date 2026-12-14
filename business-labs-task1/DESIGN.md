# Design

## What I built (Task 1: Knowledge Brain)

```
sitemap.xml ──► crawler (robots.txt, 1.5 s between requests, retries) ──► parser ──► store (JSON files)
                         ▲                                                            │
   refresh: sitemap diff ┘  added / updated / removed                                 ▼
                                                               search index (TF-IDF, ~120-word chunks + screenshot captions)
                                                                                      │
 chat page / POST /ask ──► search ──► "do I know this?" check ──► answer + source URLs + screenshots
                                              │ no
                                              ▼
                                      expert task ──► expert answers ──► stored as an article ──► index rebuilt
```

- **Crawl:** reads the sitemap, keeps only `/support/solutions/articles/` pages, obeys robots.txt (including its
  crawl delay), sends one request at a time, retries 429/5xx with backoff, saves after every article so a stopped
  crawl resumes where it left off. `--limit` caps how many articles are read.
- **Daily refresh:** compares the sitemap's `lastmod` dates with what is stored: fetches new and changed articles,
  deletes removed ones, logs the counts. It is a command (`python run.py refresh`) meant to be run by cron or Windows
  Task Scheduler.
- **Images:** each screenshot keeps its URL, alt text and the text just before it, so screenshots are searchable and
  shown next to answers. With an API key, `describe-images` adds a Claude description of each screenshot.
- **Answers:** local TF-IDF search. Two checks decide whether to answer: the search score, and how much of the
  question's important wording the best article actually contains (rare words weigh more). Without a key the answer
  is the best-matching sentences; with a key, Claude writes the answer only from the retrieved passages and must cite them.
- **Human loop:** unanswered questions become expert tasks. An expert's answer is stored as a new article
  (`source: expert`) and is searchable immediately.

## Choices and why

- **TF-IDF instead of embeddings:** works offline, costs nothing, no extra model download, good enough for a few
  hundred articles. Weak on synonyms (eval question 1 shows this).
- **JSON files instead of a database:** simplest thing that survives restarts for this size. A real deployment would use SQLite or Postgres.
- **Model:** Claude Opus 5.5 at medium effort, with Anthropic's server-side fallback switched on, configurable by
  `CLAUDE_MODEL` / `CLAUDE_EFFORT`. I did not compare models, because I had no API key while building.

## What I dropped

- **Task 2 and Task 3:** not built. I had a few hours, and one finished, tested piece is worth more than three half-built ones.
- **Demo video:** not made.
- **Live crawl run:** the build machine could not reach the help center, so the crawler is tested only against a fake site.

## What would break first

- HTML selectors are untested on the live site; if the help center changes its layout, bodies come back empty.
- The "do I know this?" thresholds were tuned on the same 25 questions they are tested on (no separate test set).
- A question worded with synonyms the article never uses can be answered from the wrong article (eval question 1).
- JSON storage rewrites the whole file on every save; fine for hundreds of articles, slow for tens of thousands.

## Next steps

1. Run the live crawl, fix selectors, re-run evals on full articles.
2. Add embeddings (or hybrid search) for synonyms; write a held-out eval set.
3. Evaluate Claude mode against extractive mode on the same questions, with cost per question.
4. Move storage to SQLite and schedule `refresh` daily.
