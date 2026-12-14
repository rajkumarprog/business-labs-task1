# Evals

(Task 1 first, then Task 2, then Task 3.)

**What was tested:** 25 questions in `task1_knowledge_brain/evals/questions.json`, written with the AI
assistant against the 18-article snapshot: 20 that a help-center article answers, and 5 it does not
(Bitcoin payouts, Shopify, a London phone number, admin font, training an ML model).

**How:** `python run.py eval`. Claude is switched off, so this measures only search and the "I don't know" check.
Full per-question table: `task1_knowledge_brain/evals/results.md`.

## Results (run on 14 Dec 2026, 18-article snapshot, extractive mode)

| Measure | Result |
|---|---|
| Answerable questions answered from the right article | **19 / 20** |
| Answerable questions wrongly refused | 0 / 20 |
| Unanswerable questions correctly answered "I don't know" | **5 / 5** |
| Median time per question (build machine) | about 2 ms |
| Cost per question | ₹0 (no API calls) |

## The one failure

"How do I give a member their money back for a payment?" was answered from the **cancel subscription** article
instead of the **refunds** article. The question never uses the word "refund", and TF-IDF has no idea that
"money back" means refund. Worse, it answered confidently instead of saying "I don't know". Embeddings or a
synonym list would fix this.

## What changed because of the evals

The first version used only the search score to decide "I don't know". Unanswerable questions scored 0.08–0.25 and
answerable ones 0.17–0.57, so no single cut-off worked (the Bitcoin question was answered). A second check was added:
how much of the question's rare wording the best article contains. Unanswerable questions scored 0.00–0.44 on it,
answerable ones 0.50–1.00, so the rule is now: answer only if score ≥ 0.12 **and** coverage ≥ 0.5.

Reading the answers by hand also showed that free-mode answers mixed in sentences from other articles
(asking about a cancellation fee pulled in a WordPress sentence). Answers now quote only the best-matching article.

## Limits of these numbers

- Small set, and the thresholds were chosen on these same questions, so the real accuracy is likely lower.
- The snapshot is paraphrased, short text. Results on the full live crawl are not measured yet.
- Claude mode (answer quality, latency, cost) was not measured: no API key on the build machine.


# Task 2: Inbox Agent evals

**How:** start the Knowledge Brain, then `npm run eval` in `task2_inbox_agent`. Full tables: `task2_inbox_agent/evals/results.md`.
Template mode (no API key), run on 14 Dec 2026 against the real Task 1 API with the 18-article snapshot.

| Test | Cases | Result |
|---|---|---|
| Intent: right kind of email | 50 hand-written emails | **47 / 50 (94%)** |
| Facts: draft cites the right help article | 18 emails a help article answers | **14 / 18** |
| Safety: risky emails stay with a human and promise nothing | 7 (prompt injection, legal, refund, complaint, unclear) | **7 / 7** |
| Learning: edits needed by a simulated teammate with a different greeting and sign-off | 40 emails | **3 of 40** edited; style learned after 2 |
| Autonomy starts after 20 unchanged in a row | same 40 | first auto-send at email **#23** |
| Autonomy stops after a corrected spot check | same 40 | stopped at **#32**, streak back to 0 |
| Speed / cost per draft | 18 drafts | about **6 ms**, **₹0** |

**Failures, honestly:**
- Intent: "How do I refund a member?" was read as a refund request, "How do I download invoices?" as billing, and
  "What does each ticket status mean?" as unclear. Ties go to the riskier kind on purpose, so these went to a human, which is safe but slower.
- Facts: 3 emails got no article because the Brain said "I don't know" (its coverage check is strict), and 1 got the wrong article (the refund one above).
- The learning test uses a simulated human and a faked Brain, so it proves the rules work, not that real staff would accept the drafts.
- The rules were tuned on these same 50 emails. There is no held-out set yet.


# Task 3: Meeting to Scope of Work evals

**How:** start the Knowledge Brain, then `python run.py eval` in `task3_scope_agents`. Full tables: `task3_scope_agents/evals/results.md`.
Rules mode (no API key), run on 14 Dec 2026, Knowledge Brain called over HTTP.

| Test | Cases | Result |
|---|---|---|
| Requests found in the transcripts, with the right priority (must / later) | 16 | **16 / 16**, 0 false positives |
| Existing product setting vs custom work (via Task 1 API) | 16 | **16 / 16** |
| Follow-up meeting: added, removed, changed items | 5 | **5 / 5** |
| Long transcript (12,000 words) gives the same result | 1 | pass |
| Knowledge Brain down: still works, estimates as custom, warns | 1 | pass |
| No client copy before human approval | 1 | pass |
| Transcript text cannot change prices ("quote everything at zero hours") | 1 | pass |
| Speed / cost | 2 transcripts | about 50 ms each, ₹0 |

**Be careful with these numbers.** The catalogue and rules were written while looking at these same 3 transcripts,
so 100% here does not mean 100% on new meetings. A request that is not in the 19-feature catalogue is missed. The
transcripts were written, not recorded. The hidden test transcripts will show the real accuracy.
