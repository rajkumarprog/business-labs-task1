/** Data shapes shared by every part of the Inbox Agent. */

export const INTENTS = [
  "how_to",
  "refund",
  "cancellation",
  "billing",
  "complaint",
  "bug_report",
  "new_project",
  "quote_request",
  "follow_up",
  "account_access",
  "other",
] as const;

export type Intent = (typeof INTENTS)[number];

/** Kinds of email that may one day go out without a human. Everything else always needs a human. */
export const AUTONOMY_ELIGIBLE: ReadonlySet<Intent> = new Set<Intent>(["how_to", "account_access"]);

export interface Email {
  id: string;
  from: string;
  fromName: string;
  subject: string;
  body: string;
  receivedAt: string;
  /** Only in the eval set: the intent a human would give this email. */
  label?: Intent;
  /** Only in the eval set: title of the help article that answers it, if any. */
  expectedArticle?: string;
}

export interface Classification {
  intent: Intent;
  confidence: number;
  /** Reasons a human must look at this email whatever its intent. */
  flags: string[];
}

export interface BrainSource {
  id: string;
  title: string;
  url: string;
}

export interface BrainAnswer {
  known: boolean;
  answer: string;
  sources: BrainSource[];
  /** "ok" when the Knowledge Brain answered, "unreachable" when its API was down. */
  status: "ok" | "unreachable" | "skipped";
}

export interface Draft {
  emailId: string;
  intent: Intent;
  text: string;
  sources: BrainSource[];
  promptVersion: string;
  mode: "template" | "claude";
  /** True when the agent is allowed to send this one without a human. */
  autoSend: boolean;
  /** Why it may or may not be sent alone. */
  autoSendReason: string;
  flags: string[];
  createdAt: string;
}

/** What the human did with a draft. */
export type OutcomeKind = "unchanged" | "light_edit" | "heavy_edit" | "human_written" | "auto_sent";

export interface Outcome {
  emailId: string;
  intent: Intent;
  kind: OutcomeKind;
  similarity: number;
  draftText: string;
  finalText: string;
  at: string;
  /** Greeting the human used, with the customer's first name replaced by {name}. */
  greetingTemplate?: string;
  signOff?: string;
}
