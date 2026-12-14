/**
 * Writes the reply. Two modes:
 * - template (default, free): a reply per kind of email, filled with the Knowledge Brain's answer and the
 *   greeting / sign-off the team taught it.
 * - claude (when ANTHROPIC_API_KEY is set): Claude writes the reply from the same facts with prompts/draft_v1.md
 *   and the team's last real replies as examples. If Claude fails, we fall back to the template.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { BrainAnswer, Email, Intent } from "./types.js";
import type { LearningState } from "./learn.js";

export const PROMPT_VERSION = "draft_v1";
const PROMPT_PATH = fileURLToPath(new URL(`../prompts/${PROMPT_VERSION}.md`, import.meta.url));
export const CLAUDE_MODEL = process.env.CLAUDE_MODEL ?? "claude-sonnet-5-5";

const DEFAULT_GREETING = "Hi {name},";
const DEFAULT_SIGN_OFF = "Best regards,\nSupport Team";

const OPENERS: Record<Intent, string> = {
  how_to: "Thanks for your question. Here is how to do it:",
  refund: "Thanks for letting us know. I have passed your refund request to our billing team, and they will check your account and reply within one working day.",
  cancellation: "Sorry to hear you want to cancel. I have passed this to our accounts team so they can confirm the next steps and any final dates with you.",
  billing: "Thanks for reaching out about billing. Here is what I found:",
  complaint: "I am sorry about this experience. A senior member of our team is now looking at your message and will contact you personally today.",
  bug_report: "Thanks for reporting this. I have logged it with our technical team. To help them, could you send the page link and a screenshot of what you see?",
  new_project: "Thanks for thinking of us for your project. I would love to understand it better. Could we book a 30-minute call this week? Please share two times that suit you.",
  quote_request: "Thanks for asking. To give you an accurate quote, could you share the main features you need, any examples you like, and your target launch date?",
  follow_up: "Thanks for following up, and sorry for the wait. I am checking the latest status now and will update you shortly.",
  account_access: "Sorry you are having trouble getting in. Here is what usually fixes it:",
  other: "Thanks for your message. A teammate will read it and get back to you shortly.",
};

/** Kinds of email where the Brain's help-center answer is useful in the reply. */
const USES_FACTS: ReadonlySet<Intent> = new Set<Intent>(["how_to", "billing", "account_access", "cancellation", "refund"]);

export interface DraftResult {
  text: string;
  mode: "template" | "claude";
}

export function templateDraft(email: Email, intent: Intent, brain: BrainAnswer, state: LearningState): string {
  const style = state.style[intent] ?? state.style.all;
  const first = email.fromName.split(" ")[0] || "there";
  const greeting = (style?.greeting ?? DEFAULT_GREETING).replace("{name}", first);
  const signOff = style?.signOff ?? DEFAULT_SIGN_OFF;
  const parts = [greeting, "", OPENERS[intent]];
  if (USES_FACTS.has(intent)) {
    if (brain.known && brain.answer) {
      parts.push("", brain.answer.trim());
      const src = brain.sources[0];
      if (src) parts.push("", `Helpful article: ${src.title} - ${src.url}`);
    } else if (intent === "how_to" || intent === "account_access" || intent === "billing") {
      parts.push("", "I want to give you the right answer, so a teammate is checking this and will reply shortly.");
    }
  }
  parts.push("", signOff);
  return parts.join("\n");
}

export async function claudeDraft(email: Email, intent: Intent, brain: BrainAnswer, state: LearningState): Promise<string | null> {
  const key = process.env.ANTHROPIC_API_KEY;
  if (!key) return null;
  const system = readFileSync(PROMPT_PATH, "utf8");
  const examples = (state.examples[intent] ?? []).slice(-3).map((e) => `<example>\n${e}\n</example>`).join("\n");
  const facts = brain.known
    ? `${brain.answer}\nSources:\n${brain.sources.map((s) => `- ${s.title}: ${s.url}`).join("\n")}`
    : "No help-center answer was found.";
  const user = `<intent>${intent}</intent>\n<facts>\n${facts}\n</facts>\n<examples>\n${examples}\n</examples>\n<email from="${email.fromName}">\nSubject: ${email.subject}\n\n${email.body}\n</email>`;
  try {
    const res = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json" },
      body: JSON.stringify({ model: CLAUDE_MODEL, max_tokens: 600, system, messages: [{ role: "user", content: user }] }),
      signal: AbortSignal.timeout(30000),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as { content?: Array<{ type: string; text?: string }>; stop_reason?: string };
    if (data.stop_reason === "refusal") return null;
    const text = (data.content ?? []).filter((b) => b.type === "text").map((b) => b.text ?? "").join("").trim();
    return text || null;
  } catch {
    return null;
  }
}

export async function writeDraft(email: Email, intent: Intent, brain: BrainAnswer, state: LearningState): Promise<DraftResult> {
  const fromClaude = await claudeDraft(email, intent, brain, state);
  if (fromClaude) return { text: fromClaude, mode: "claude" };
  return { text: templateDraft(email, intent, brain, state), mode: "template" };
}
