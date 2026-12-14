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

## Task 2: Inbox Agent (TypeScript, strict mode)

```
email ──► classify (keyword rules + risk flags) ──► ask Task 1: POST /ask ──► draft (template or Claude)
                                                                               │
                         autonomy check: low-risk kind? brain knew? no flags? 20 unchanged in a row? ──► auto-send
                                                                               │ otherwise
                                                                               ▼
                                         human sends / edits / rewrites ──► outcome recorded ──► learning
                                                                               (greeting, sign-off, examples, streak)
```

How the three tasks connect: Task 2 (and Task 3, if built) only talk to Task 1 over HTTP (`POST /ask`). Task 2 never imports Task 1 code.

- **Understanding the email:** weighted keyword rules for 11 kinds of email (how-to, refund, cancellation, billing,
  complaint, bug report, new project, quote, follow-up, login help, other). Free, instant and explainable. Money and
  anger rules win ties, because missing those costs most. It also flags prompt injection ("ignore previous
  instructions"), legal or privacy threats, and very long emails.
- **Facts:** the question sentence of the email goes to the Knowledge Brain. 8-second timeout and one retry. If the
  Brain is down, the draft says a teammate will check, is flagged `brain_unreachable`, and is never auto-sent.
- **Draft:** a reply per kind of email. How-to, login and billing replies include the Brain's answer and the source
  link. Refunds, complaints, quotes and new projects never promise anything: they hand over to a person.
- **What "the same kind" means:** the same intent. **What "without changing" means:** word-level similarity of 0.98
  or more between draft and sent text (ignoring case and spacing). 0.8 to 0.98 is a light edit; below 0.8 a heavy edit.
- **Learning:** every send is stored as an outcome. When a human changes the greeting or sign-off the same way twice
  in a row, future drafts use it. Each learned change is kept in a history so it can be undone from the screen. The
  last 5 real replies per kind are kept as examples for Claude mode.
- **Autonomy:** only how-to and login-help emails can ever go out alone. They need 20 unchanged sends in a row, a
  Brain answer, and no flags. Every 5th auto reply is held for a human spot check; any edit there resets the streak to 0.
  Refunds, cancellations, complaints, quotes and new projects always need a human.
- **Storage:** one JSON file (`data/state.json`). Fine for a demo; a real team would use a database.
- **Model:** templates by default. With a key, Claude Sonnet 5.5 writes drafts (`prompts/draft_v1.md`, versioned).
  Not compared with other models, because there was no API key on the build machine.

### What would break first (Task 2)

- Keyword rules miss emails worded in unusual ways; 3 of 50 test emails were misread (see EVALS.md).
- If the Brain gives the wrong article, the draft repeats it confidently (1 of 18 how-to emails).
- Style learning only covers greeting and sign-off; it does not learn wording inside the body.

## Task 3: Meeting to Scope of Work (Python)

```
transcripts ─► Listener ─► Clarifier ─► Product expert ──POST /ask──► Task 1 Knowledge Brain
  (chunked)    requests    questions    setting or custom?
                                │
                                ▼
                 Estimator ─► Reviewer ─► Proposal writer ─► DRAFT ─► human approves ─► client copy
                 hours        contingency, warnings
 follow-up meeting ─► same team ─► Change tracker: new (quote extra) / removed / changed
```

How all three connect: Task 2 and Task 3 each call Task 1's `POST /ask`. Neither imports Task 1 code.

- **Seven agents, one job each**, passing typed pydantic objects (`scope/models.py`): Listener, Clarifier, Product
  expert, Estimator, Reviewer, Change tracker, Proposal writer. They are plain functions so each can be tested alone
  and swapped for a Claude-backed version later.
- **Listener:** reads only the client's lines, clause by clause, and matches them to a catalogue of 19 common
  directory-site features (`scope/catalogue.py`). It keeps the client's own words as evidence. "Maybe later" makes an
  item "later" (out of this phase); "drop the…" removes it. Later meetings are read after earlier ones, so the last word wins.
- **Long transcripts:** read in 1,200-word windows with 150 words of overlap, so a request spoken at a window edge is not lost.
- **Clarifier:** asks the questions a senior consultant would ask: vague words ("better", "modern", "easy"), a missing
  budget or launch date, a sample of the import file, which pages need the second language.
- **Product expert:** asks the Knowledge Brain about each feature. It only counts as an existing setting if the Brain
  knew the answer and the source article's title matches the feature. If the Brain is down, everything is estimated as custom and the reviewer warns.
- **Estimator:** config hours when a setting exists, custom hours otherwise, plus 15% testing and 4 h of project calls.
- **Reviewer:** adds 20% contingency on custom work and warns about very large scopes, native apps, many open questions, or a missing Brain.
- **Human approval:** proposals are saved as `_DRAFT`. Only `python run.py approve` (or the Approve button) writes the `_FOR_CLIENT` copy.
- **Model:** rules by default. With a key, Claude Sonnet 5.5 only rewrites the proposal's wording (`prompts/proposal_v1.md`); prices and items come from the rules.

### What would break first (Task 3)

- The feature catalogue has 19 entries. A request outside it (say, "a loyalty points system") is missed entirely.
  This is the biggest weakness. A Claude-based listener is the next step.
- Hours are first guesses, not measured from real projects.
- The rules were tuned on the same 3 transcripts they are tested on.

## Choices and why (Task 1)

- **TF-IDF instead of embeddings:** works offline, costs nothing, no extra model download, good enough for a few
  hundred articles. Weak on synonyms (eval question 1 shows this).
- **JSON files instead of a database:** simplest thing that survives restarts for this size. A real deployment would use SQLite or Postgres.
- **Model:** Claude Opus 5.5 at medium effort, with Anthropic's server-side fallback switched on, configurable by
  `CLAUDE_MODEL` / `CLAUDE_EFFORT`. I did not compare models, because I had no API key while building.

## What I dropped

- **Demo video:** not made. Tasks 2 and 3 were added on the last day.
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
