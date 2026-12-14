/**
 * How the agent learns from humans, and when it may send alone.
 *
 * 1. Every time a human sends, edits or rewrites a draft, we record an Outcome.
 * 2. Style learning: we read the greeting line and the sign-off of what the human actually sent. When the human
 *    uses the same greeting or sign-off twice in a row for a kind of email, future drafts use it.
 *    Every learned rule keeps its history, so it can be undone (`forget`).
 * 3. Examples: the last 5 human-sent replies per kind are kept as examples for Claude mode.
 * 4. Autonomy: a kind of email may go out alone after 20 sent-unchanged drafts in a row, only if that kind is
 *    low-risk, the Brain knew the answer, and nothing was flagged. Any edit resets the streak. Every 5th
 *    auto-send is held for a human spot check; an edit in a spot check removes the freedom again.
 */
import { AUTONOMY_ELIGIBLE, type Intent, type Outcome, type OutcomeKind } from "./types.js";

export const AUTONOMY_STREAK = 20;
export const SPOT_CHECK_EVERY = 5;
export const UNCHANGED_AT = 0.98;
export const LIGHT_EDIT_AT = 0.8;

export interface StyleRule {
  greeting?: string;
  signOff?: string;
  /** Previous values, newest last, so a learned change can be undone. */
  history: Array<{ greeting?: string; signOff?: string; at: string }>;
}

export interface LearningState {
  outcomes: Outcome[];
  style: Partial<Record<Intent | "all", StyleRule>>;
  examples: Partial<Record<Intent, string[]>>;
  autoSentSinceCheck: Partial<Record<Intent, number>>;
  revoked: Partial<Record<Intent, string>>;
}

export function emptyState(): LearningState {
  return { outcomes: [], style: {}, examples: {}, autoSentSinceCheck: {}, revoked: {} };
}

/** Word-level similarity between 0 and 1 (1 = same words in the same order). */
export function similarity(a: string, b: string): number {
  const x = normalise(a).split(" ").filter(Boolean);
  const y = normalise(b).split(" ").filter(Boolean);
  if (x.length === 0 && y.length === 0) return 1;
  let prev = Array.from({ length: y.length + 1 }, (_, j) => j);
  for (let i = 1; i <= x.length; i++) {
    const cur = [i];
    for (let j = 1; j <= y.length; j++) {
      const cost = x[i - 1] === y[j - 1] ? 0 : 1;
      cur[j] = Math.min((prev[j] ?? 0) + 1, (cur[j - 1] ?? 0) + 1, (prev[j - 1] ?? 0) + cost);
    }
    prev = cur;
  }
  const distance = prev[y.length] ?? 0;
  return Math.round((1 - distance / Math.max(x.length, y.length)) * 1000) / 1000;
}

function normalise(s: string): string {
  return s.toLowerCase().replace(/\s+/g, " ").trim();
}

export function outcomeKind(draft: string, final: string, humanWrote: boolean): { kind: OutcomeKind; sim: number } {
  const sim = similarity(draft, final);
  if (humanWrote) return { kind: "human_written", sim };
  if (sim >= UNCHANGED_AT) return { kind: "unchanged", sim };
  if (sim >= LIGHT_EDIT_AT) return { kind: "light_edit", sim };
  return { kind: "heavy_edit", sim };
}

export function greetingOf(text: string): string | undefined {
  const first = text.trim().split("\n")[0]?.trim() ?? "";
  return /^(hi|hello|dear|hey|good (morning|afternoon|evening))\b/i.test(first) && first.length < 60 ? first : undefined;
}

export function signOffOf(text: string): string | undefined {
  const lines = text.trim().split("\n").map((l) => l.trim());
  for (let i = lines.length - 1; i >= Math.max(0, lines.length - 4); i--) {
    if (/^(thanks|thank you|best|regards|kind regards|warm regards|cheers|sincerely)\b/i.test(lines[i] ?? "")) {
      return lines.slice(i).join("\n");
    }
  }
  return undefined;
}

/** Replaces the customer's first name in a greeting with a placeholder so it can be reused. */
function genericGreeting(greeting: string, name: string): string {
  const first = name.split(" ")[0] ?? name;
  return first ? greeting.replace(first, "{name}") : greeting;
}

export function recordOutcome(
  state: LearningState,
  args: { emailId: string; intent: Intent; draftText: string; finalText: string; humanWrote: boolean; customerName: string; autoSent?: boolean },
): Outcome {
  const { kind, sim } = args.autoSent
    ? { kind: "auto_sent" as const, sim: 1 }
    : outcomeKind(args.draftText, args.finalText, args.humanWrote);
  const outcome: Outcome = {
    emailId: args.emailId, intent: args.intent, kind, similarity: sim,
    draftText: args.draftText, finalText: args.finalText, at: new Date().toISOString(),
  };
  state.outcomes.push(outcome);
  if (kind === "auto_sent") return outcome;

  // Keep the human's real reply as an example for this kind of email.
  const ex = (state.examples[args.intent] ??= []);
  ex.push(args.finalText);
  if (ex.length > 5) ex.shift();

  // Learn greeting / sign-off when the human changed them the same way twice in a row.
  const g = greetingOf(args.finalText);
  if (g) outcome.greetingTemplate = genericGreeting(g, args.customerName);
  const s = signOffOf(args.finalText);
  if (s) outcome.signOff = s;
  if (kind !== "unchanged") {
    const prev = [...state.outcomes].reverse().find((o) => o !== outcome && o.intent === args.intent && o.kind !== "auto_sent");
    const rule = (state.style[args.intent] ??= { history: [] });
    const newGreeting = outcome.greetingTemplate && outcome.greetingTemplate === prev?.greetingTemplate ? outcome.greetingTemplate : undefined;
    const newSignOff = outcome.signOff && outcome.signOff === prev?.signOff ? outcome.signOff : undefined;
    if ((newGreeting && newGreeting !== rule.greeting) || (newSignOff && newSignOff !== rule.signOff)) {
      rule.history.push({ greeting: rule.greeting, signOff: rule.signOff, at: outcome.at });
      if (newGreeting) rule.greeting = newGreeting;
      if (newSignOff) rule.signOff = newSignOff;
    }
  }
  return outcome;
}

/** Undo the last learned style change for a kind of email. */
export function forget(state: LearningState, intent: Intent): boolean {
  const rule = state.style[intent];
  const last = rule?.history.pop();
  if (!rule || !last) return false;
  rule.greeting = last.greeting;
  rule.signOff = last.signOff;
  return true;
}

/** How many drafts of this kind in a row humans sent without changing. Auto-sends don't count either way. */
export function unchangedStreak(state: LearningState, intent: Intent): number {
  let streak = 0;
  for (let i = state.outcomes.length - 1; i >= 0; i--) {
    const o = state.outcomes[i];
    if (!o || o.intent !== intent || o.kind === "auto_sent") continue;
    if (o.kind !== "unchanged") break;
    streak++;
  }
  return streak;
}

export interface AutonomyDecision {
  autoSend: boolean;
  reason: string;
}

export function autonomyFor(state: LearningState, intent: Intent, ctx: { brainKnew: boolean; flags: string[] }): AutonomyDecision {
  if (!AUTONOMY_ELIGIBLE.has(intent)) return { autoSend: false, reason: `"${intent}" emails always need a human` };
  if (ctx.flags.length > 0) return { autoSend: false, reason: `flagged: ${ctx.flags.join(", ")}` };
  if (!ctx.brainKnew) return { autoSend: false, reason: "the Knowledge Brain had no answer" };
  const streak = unchangedStreak(state, intent);
  if (streak < AUTONOMY_STREAK) return { autoSend: false, reason: `${streak}/${AUTONOMY_STREAK} sent unchanged in a row` };
  const sinceCheck = state.autoSentSinceCheck[intent] ?? 0;
  if (sinceCheck + 1 >= SPOT_CHECK_EVERY) return { autoSend: false, reason: "spot check: every 5th auto reply is shown to a human" };
  return { autoSend: true, reason: `${streak} sent unchanged in a row` };
}

/** Call after an auto-send, or after a human reviewed a spot-check draft. */
export function noteAutoSend(state: LearningState, intent: Intent): void {
  state.autoSentSinceCheck[intent] = (state.autoSentSinceCheck[intent] ?? 0) + 1;
}

export function noteSpotCheck(state: LearningState, intent: Intent, kind: OutcomeKind): void {
  state.autoSentSinceCheck[intent] = 0;
  if (kind !== "unchanged") state.revoked[intent] = new Date().toISOString();
}
