# AI log

**Plainly: this project (Tasks 1, 2 and 3) was built with an AI coding assistant (Claude).** The assistant
wrote the code, tests, eval questions and these documents. I chose the scope (Task 1 only, given the deadline),
and before any review I will go through every file with [EXPLAIN.md](EXPLAIN.md) so I can explain and change it myself.

## How the work went

1. Asked the assistant to build a small, honest Task 1: polite crawler, daily sitemap refresh, search with
   source links, "I don't know" plus a human-expert loop, a chat page, tests and evals.
2. The assistant could not reach the help-center site from its machine, so it built the crawler against a fake
   site in tests and made an 18-article starter snapshot from a web-reading tool (paraphrased, and labelled so).
3. It wrote 25 eval questions, ran them, and changed the design when the numbers showed a problem (below).

## One AI suggestion that was rejected

The first "I don't know" rule was a single search-score threshold (0.12). The test with an unanswerable question
("Does Brilliant Directories support Bitcoin payouts to members?") failed: it scored 0.19, above the threshold, so the bot
answered it instead of saying "I don't know". Raising the threshold would have refused real questions too (the lowest correct one
scored 0.165). So the score-only rule was rejected and replaced with score **plus** a coverage check of the
question's rare words. Results are in [EVALS.md](EVALS.md).

## Things the AI could not verify

- Live crawl against the real help center (blocked from the build machine).
- Claude answer mode (no API key on the build machine).

## Task 2 (added on the last day)

- Asked the assistant to add Task 2 as a TypeScript Inbox Agent that calls Task 1 only over its API.
- **Rejected AI output:** the first learning simulation showed the agent never reached auto-send. The cause was the
  test's fake human adding a second sign-off to every reply, so every draft looked edited. The test was fixed rather
  than loosening the 0.98 "unchanged" threshold, because loosening it would let real edits count as unchanged.
- **Caught by a test:** the prompt-injection check missed "ignore all previous instructions" (two words between
  "ignore" and "instructions"). The rule was widened and a test now covers it.

## Task 3 (added on the last day)

- Asked the assistant for a Python team of small agents that turns transcripts into scope, estimate and proposal,
  checks product settings through Task 1's API, tracks changes between meetings, and needs human approval.
- **Bug found while building:** plain substring matching made "important" count as "import" and "roadmap" as "map".
  It was replaced with whole-word matching, and a test covers it.
- **Rejected:** letting the follow-up meeting's change report ignore items the client had marked "later". When the
  client later dropped the mobile app completely, the report said nothing was removed, so the rule was changed.
