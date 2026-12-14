/**
 * The Inbox Agent's screen and API: http://127.0.0.1:8100
 * Needs the Knowledge Brain (Task 1) running on BRAIN_URL (default http://127.0.0.1:8000).
 */
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { InboxAgent } from "./agent.js";
import { BRAIN_URL } from "./brain.js";
import { INTENTS, type Email, type Intent } from "./types.js";

const root = (p: string): string => fileURLToPath(new URL(`../${p}`, import.meta.url));
const PORT = Number(process.env.PORT ?? 8100);
const agent = new InboxAgent(root("data/state.json"));

function send(res: ServerResponse, status: number, body: unknown): void {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let raw = "";
  for await (const chunk of req) {
    raw += String(chunk);
    if (raw.length > 100_000) throw new Error("Body too large");
  }
  const parsed: unknown = raw ? JSON.parse(raw) : {};
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) throw new Error("Body must be a JSON object");
  return parsed as Record<string, unknown>;
}

function str(v: unknown, field: string, max = 10_000): string {
  if (typeof v !== "string" || !v.trim() || v.length > max) throw new Error(`"${field}" must be a non-empty string`);
  return v;
}

async function route(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? "/", "http://localhost");
  const parts = url.pathname.split("/").filter(Boolean);
  const method = req.method ?? "GET";

  if (method === "GET" && url.pathname === "/") {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    res.end(readFileSync(root("public/index.html")));
    return;
  }
  if (method === "GET" && url.pathname === "/api/health") {
    let brain = "unreachable";
    try {
      const r = await fetch(`${BRAIN_URL}/health`, { signal: AbortSignal.timeout(2000) });
      if (r.ok) brain = "ok";
    } catch { /* stays unreachable */ }
    return send(res, 200, { status: "ok", brain, brainUrl: BRAIN_URL });
  }
  if (method === "GET" && url.pathname === "/api/inbox") {
    const s = agent.state;
    return send(res, 200, s.inbox.map((e) => ({ ...e, draft: s.drafts[e.id] ?? null, sent: s.sent[e.id] ?? null })));
  }
  if (method === "GET" && url.pathname === "/api/stats") {
    return send(res, 200, { stats: agent.stats(), style: agent.state.learning.style, revoked: agent.state.learning.revoked });
  }
  if (method === "POST" && url.pathname === "/api/load-sample") {
    const sample = JSON.parse(readFileSync(root("data/emails.json"), "utf8")) as Email[];
    for (const e of sample) {
      const { label: _l, expectedArticle: _a, ...clean } = e;
      agent.receive(clean);
    }
    agent.save();
    return send(res, 200, { loaded: sample.length });
  }
  if (method === "POST" && url.pathname === "/api/emails") {
    const b = await readJson(req);
    const email: Email = {
      id: `m${Date.now()}`,
      fromName: str(b.fromName, "fromName", 100),
      from: str(b.from, "from", 200),
      subject: str(b.subject, "subject", 300),
      body: str(b.body, "body"),
      receivedAt: new Date().toISOString(),
    };
    agent.receive(email);
    agent.save();
    return send(res, 201, email);
  }
  // /api/emails/:id/draft  and  /api/emails/:id/send
  if (method === "POST" && parts[0] === "api" && parts[1] === "emails" && parts[2] && parts[3] === "draft") {
    return send(res, 200, await agent.process(parts[2]));
  }
  if (method === "POST" && parts[0] === "api" && parts[1] === "emails" && parts[2] && parts[3] === "send") {
    const b = await readJson(req);
    return send(res, 200, agent.humanSend(parts[2], str(b.text, "text"), b.humanWrote === true));
  }
  if (method === "POST" && parts[0] === "api" && parts[1] === "learning" && parts[3] === "undo") {
    const intent = parts[2] as Intent;
    if (!INTENTS.includes(intent)) return send(res, 400, { error: "Unknown intent" });
    return send(res, 200, { undone: agent.undoLearning(intent) });
  }
  send(res, 404, { error: "Not found" });
}

createServer((req, res) => {
  route(req, res).catch((err: unknown) => send(res, 400, { error: err instanceof Error ? err.message : String(err) }));
}).listen(PORT, "127.0.0.1", () => {
  console.log(`Inbox Agent: http://127.0.0.1:${PORT}  (Knowledge Brain expected at ${BRAIN_URL})`);
});
