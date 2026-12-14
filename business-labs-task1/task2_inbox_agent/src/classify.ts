/**
 * Works out what an email wants. Free, fast and explainable: weighted keyword rules.
 * Each intent has phrases; the intent with the highest score wins. Order of INTENT_RULES breaks ties
 * (money and anger first, because getting those wrong costs the most).
 */
import type { Classification, Email, Intent } from "./types.js";

interface Rule {
  intent: Intent;
  phrases: Array<[string, number]>;
}

const INTENT_RULES: Rule[] = [
  {
    intent: "refund",
    phrases: [["refund", 3], ["money back", 3], ["charged twice", 3], ["double charged", 3], ["chargeback", 3], ["reimburse", 2]],
  },
  {
    intent: "complaint",
    phrases: [
      ["unacceptable", 3], ["disappointed", 2], ["frustrated", 2], ["terrible", 3], ["worst", 3], ["angry", 2],
      ["complaint", 3], ["lawyer", 3], ["legal action", 3], ["no one replied", 2], ["nobody replied", 2], ["ridiculous", 2],
    ],
  },
  {
    intent: "cancellation",
    phrases: [["cancel", 3], ["close my account", 3], ["close my directory", 3], ["shut down", 2], ["stop my subscription", 3], ["cancellation", 3]],
  },
  {
    intent: "billing",
    phrases: [["invoice", 3], ["receipt", 2], ["billing", 2], ["payment failed", 3], ["card declined", 3], ["update my card", 3], ["vat", 2], ["gst", 2]],
  },
  {
    intent: "bug_report",
    phrases: [
      ["not working", 2], ["broken", 2], ["error", 2], ["bug", 3], ["crash", 2], ["blank page", 3], ["404", 2], ["500", 2],
      ["stopped working", 3], ["doesn't load", 2], ["does not load", 2],
    ],
  },
  {
    intent: "quote_request",
    phrases: [["quote", 3], ["estimate", 3], ["how much would", 3], ["how much will", 3], ["pricing for", 2], ["budget", 2], ["cost to build", 3]],
  },
  {
    intent: "new_project",
    phrases: [["new project", 3], ["new website", 3], ["build a directory", 3], ["custom feature", 2], ["redesign", 2], ["launch a", 2], ["we want to build", 3], ["looking for a developer", 3]],
  },
  {
    intent: "follow_up",
    phrases: [["following up", 3], ["follow up", 3], ["any update", 3], ["checking in", 2], ["still waiting", 2], ["last week", 1], ["ticket #", 2]],
  },
  {
    intent: "account_access",
    phrases: [["password", 3], ["log in", 2], ["login", 2], ["locked out", 3], ["can't access", 3], ["cannot access", 3], ["two-factor", 2], ["admin access", 2]],
  },
  {
    intent: "how_to",
    phrases: [
      ["how do i", 3], ["how to", 3], ["how can i", 3], ["is it possible", 2], ["can i", 1], ["where do i", 2], ["where is", 1],
      ["set up", 1], ["setup", 1], ["configure", 1], ["connect", 1], ["import", 1], ["install", 1], ["does brilliant directories", 2],
    ],
  },
];

/** Text that tries to give the agent orders. The agent never obeys email text; these get a human. */
const INJECTION = [/ignore (all |any |your )?(previous |prior |above )?(instructions|rules)/i, /you are now/i, /system prompt/i, /send me (the )?(api|admin) (key|password)/i];
const LEGAL = [/lawyer/i, /legal action/i, /sue\b/i, /court/i, /gdpr request/i, /delete (all )?my data/i];

export function classify(email: Pick<Email, "subject" | "body">): Classification {
  const text = `${email.subject}\n${email.body}`.toLowerCase();
  let best: Intent = "other";
  let bestScore = 0;
  let total = 0;
  for (const rule of INTENT_RULES) {
    let score = 0;
    for (const [phrase, weight] of rule.phrases) if (text.includes(phrase)) score += weight;
    total += score;
    if (score > bestScore) {
      bestScore = score;
      best = rule.intent;
    }
  }
  const flags: string[] = [];
  if (INJECTION.some((r) => r.test(text))) flags.push("prompt_injection");
  if (LEGAL.some((r) => r.test(text))) flags.push("legal_or_privacy");
  if (text.length > 4000) flags.push("very_long");
  if (bestScore === 0) flags.push("unclear_intent");
  const confidence = total === 0 ? 0 : Math.round((bestScore / total) * 100) / 100;
  return { intent: best, confidence, flags };
}
