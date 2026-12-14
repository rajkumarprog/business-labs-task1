/**
 * The Inbox Agent: email in, draft out, human decision back in.
 * State (inbox, drafts, learning) is kept in data/state.json so it survives restarts.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { askBrain, questionFromEmail, type Fetcher } from "./brain.js";
import { classify } from "./classify.js";
import { PROMPT_VERSION, writeDraft } from "./draft.js";
import {
  autonomyFor, emptyState, forget, noteAutoSend, noteSpotCheck, recordOutcome, unchangedStreak,
  type LearningState,
} from "./learn.js";
import { INTENTS, type Draft, type Email, type Intent, type Outcome } from "./types.js";

export interface AgentState {
  inbox: Email[];
  drafts: Record<string, Draft>;
  sent: Record<string, { text: string; by: "human" | "agent"; at: string }>;
  learning: LearningState;
}

export class InboxAgent {
  state: AgentState;

  constructor(
    private readonly file: string | null,
    private readonly brainOpts: { baseUrl?: string; fetcher?: Fetcher } = {},
  ) {
    this.state = file && existsSync(file)
      ? (JSON.parse(readFileSync(file, "utf8")) as AgentState)
      : { inbox: [], drafts: {}, sent: {}, learning: emptyState() };
  }

  save(): void {
    if (!this.file) return;
    mkdirSync(dirname(this.file), { recursive: true });
    writeFileSync(this.file, JSON.stringify(this.state, null, 2));
  }

  receive(email: Email): void {
    if (!this.state.inbox.some((e) => e.id === email.id)) this.state.inbox.push(email);
  }

  /** Classify, fetch facts from the Knowledge Brain, write the draft, decide if it may go out alone. */
  async process(emailId: string): Promise<Draft> {
    const email = this.state.inbox.find((e) => e.id === emailId);
    if (!email) throw new Error(`No email ${emailId}`);
    const c = classify(email);
    const brain = await askBrain(questionFromEmail(email.subject, email.body), this.brainOpts);
    const flags = [...c.flags];
    if (brain.status === "unreachable") flags.push("brain_unreachable");
    const { text, mode } = await writeDraft(email, c.intent, brain, this.state.learning);
    const decision = autonomyFor(this.state.learning, c.intent, { brainKnew: brain.known, flags });
    const draft: Draft = {
      emailId, intent: c.intent, text, sources: brain.sources, promptVersion: PROMPT_VERSION, mode,
      autoSend: decision.autoSend, autoSendReason: decision.reason, flags, createdAt: new Date().toISOString(),
    };
    this.state.drafts[emailId] = draft;
    if (draft.autoSend) {
      this.state.sent[emailId] = { text, by: "agent", at: draft.createdAt };
      noteAutoSend(this.state.learning, c.intent);
      recordOutcome(this.state.learning, {
        emailId, intent: c.intent, draftText: text, finalText: text, humanWrote: false, customerName: email.fromName, autoSent: true,
      });
    }
    this.save();
    return draft;
  }

  /** A human sends the draft as is, edits it, or writes their own reply. */
  humanSend(emailId: string, finalText: string, humanWrote = false): Outcome {
    const draft = this.state.drafts[emailId];
    const email = this.state.inbox.find((e) => e.id === emailId);
    if (!draft || !email) throw new Error(`No draft for ${emailId}`);
    if (this.state.sent[emailId]) throw new Error(`${emailId} was already sent`);
    const wasSpotCheck = draft.autoSendReason.startsWith("spot check");
    const outcome = recordOutcome(this.state.learning, {
      emailId, intent: draft.intent, draftText: draft.text, finalText, humanWrote, customerName: email.fromName,
    });
    if (wasSpotCheck) noteSpotCheck(this.state.learning, draft.intent, outcome.kind);
    this.state.sent[emailId] = { text: finalText, by: "human", at: outcome.at };
    this.save();
    return outcome;
  }

  undoLearning(intent: Intent): boolean {
    const ok = forget(this.state.learning, intent);
    this.save();
    return ok;
  }

  /** Numbers for the dashboard: how often drafts go out unchanged, per kind of email. */
  stats(): Array<{ intent: Intent; handled: number; unchanged: number; edited: number; autoSent: number; streak: number }> {
    return INTENTS.map((intent) => {
      const os = this.state.learning.outcomes.filter((o) => o.intent === intent);
      return {
        intent,
        handled: os.length,
        unchanged: os.filter((o) => o.kind === "unchanged").length,
        edited: os.filter((o) => o.kind === "light_edit" || o.kind === "heavy_edit" || o.kind === "human_written").length,
        autoSent: os.filter((o) => o.kind === "auto_sent").length,
        streak: unchangedStreak(this.state.learning, intent),
      };
    }).filter((s) => s.handled > 0);
  }
}
