# AI log

**Plainly: this project was built with an AI coding assistant (Claude, through Claude Code).** The assistant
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
