# Evals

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
