"""Runs the agent team over one or more meeting transcripts and writes the results.

Nothing reaches the client until a human approves: the proposal is saved as a DRAFT, and only
`approve()` produces the client copy.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .agents import check_product, clarify, compare, estimate, listen, review
from .catalogue import BY_KEY
from .models import ChangeReport, Scope

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
PROMPT = ROOT / "prompts" / "proposal_v1.md"
RATE_INR = int(os.getenv("HOURLY_RATE_INR", "1500"))


def build_scope(project: str, transcripts: list[str], version: int, client: httpx.Client | None = None) -> Scope:
    """Later meetings are read after earlier ones, so what the client said last wins."""
    text = "\n\n".join(transcripts)
    reqs = listen(text)
    questions = clarify(text, reqs)
    checks = check_product(reqs, client)
    tasks, out_of_scope = estimate(reqs, checks)
    scope = Scope(project=project, version=version, requirements=reqs, checks=checks, tasks=tasks,
                  questions=questions, out_of_scope=out_of_scope)
    return review(scope)


def scope_markdown(s: Scope) -> str:
    checks = {c.key: c for c in s.checks}
    lines = [f"# Scope of work: {s.project} (v{s.version}, internal)", "", "## What the client asked for", ""]
    for r in s.requirements:
        c = checks.get(r.key)
        how = f"existing setting ([{c.source_title}]({c.source_url}))" if c and c.existing_setting else "custom work"
        lines.append(f"- **{r.title}** [{r.priority}] - {how}. Client said: \"{r.quote}\"")
    lines += ["", "## Tasks and hours", "", "| Task | Type | Hours |", "|---|---|---|"]
    lines += [f"| {t.title} | {t.kind} | {t.hours} |" for t in s.tasks]
    lines += [f"| **Total** | | **{s.total_hours}** |", f"| Contingency (20% of custom work) | | {s.contingency_hours} |", ""]
    if s.out_of_scope:
        lines += ["## Not in this phase", ""] + [f"- {o}" for o in s.out_of_scope] + [""]
    lines += ["## Questions to ask the client", ""] + [f"- {q}" for q in s.questions] + [""]
    if s.review_notes:
        lines += ["## Reviewer notes", ""] + [f"- {n}" for n in s.review_notes] + [""]
    return "\n".join(lines)


def changes_markdown(c: ChangeReport) -> str:
    lines = ["# What changed since the last meeting", ""]
    lines += ["## New (outside the agreed scope: quote separately)", ""] + ([f"- {x}" for x in c.extra_to_quote] or ["- nothing"]) + [""]
    lines += ["## Removed", ""] + ([f"- {x}" for x in c.removed] or ["- nothing"]) + [""]
    lines += ["## Changed", ""] + ([f"- {x}" for x in c.changed] or ["- nothing"]) + [""]
    lines += [f"Hours: {c.hours_before} → {c.hours_after}", ""]
    return "\n".join(lines)


def proposal_markdown(s: Scope) -> str:
    """Template proposal. With ANTHROPIC_API_KEY, Claude rewrites it in friendlier words from the same facts."""
    hours = s.total_hours + s.contingency_hours
    low, high = round(s.total_hours * RATE_INR, -3), round(hours * RATE_INR, -3)
    config = [t for t in s.tasks if t.kind == "config"]
    lines = [f"# Proposal: {s.project}", "", "## What we will deliver", ""]
    lines += [f"- {BY_KEY[r.key].title}" for r in s.requirements if r.priority != "later"]
    if config:
        lines += ["", "## How we keep the cost down", "",
                  f"{len(config)} of your requests can be done with settings the platform already has, so we configure them instead of writing new code:", ""]
        lines += [f"- {t.title.replace('Configure: ', '')}" for t in config]
    lines += ["", "## Price and time", "",
              f"Estimated {s.total_hours} to {hours} hours, about ₹{int(low):,} to ₹{int(high):,} at ₹{RATE_INR:,}/hour.",
              "The final price is confirmed after the open questions below are answered.", ""]
    if s.out_of_scope:
        lines += ["## Not included (can be quoted later)", ""] + [f"- {o}" for o in s.out_of_scope] + [""]
    lines += ["## Questions for you", ""] + [f"- {q}" for q in s.questions] + [""]
    lines += ["## Next step", "", "Reply to approve this proposal, and we will book a kick-off call.", ""]
    text = "\n".join(lines)
    return claude_polish(text) or text


def claude_polish(text: str) -> str | None:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
            "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), "max_tokens": 2000,
                  "system": PROMPT.read_text(encoding="utf-8"), "messages": [{"role": "user", "content": text}]})
        r.raise_for_status()
        data = r.json()
        if data.get("stop_reason") == "refusal":
            return None
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip() or None
    except (httpx.HTTPError, ValueError):
        return None


def run(project: str, transcript_files: list[Path], client: httpx.Client | None = None) -> Path:
    """Meeting 1 → scope v1. Each further meeting → a new version plus a change report."""
    out = OUTPUT / project
    out.mkdir(parents=True, exist_ok=True)
    texts = [p.read_text(encoding="utf-8") for p in transcript_files]
    previous: Scope | None = None
    for i in range(1, len(texts) + 1):
        s = build_scope(project, texts[:i], i, client)
        (out / f"scope_v{i}.json").write_text(s.model_dump_json(indent=2), encoding="utf-8")
        (out / f"scope_v{i}.md").write_text(scope_markdown(s), encoding="utf-8")
        (out / f"proposal_v{i}_DRAFT.md").write_text("> DRAFT: not sent. A human must run `python run.py approve " + project + "`.\n\n" + proposal_markdown(s), encoding="utf-8")
        if previous:
            (out / f"changes_v{i}.md").write_text(changes_markdown(compare(previous, s)), encoding="utf-8")
        previous = s
    (out / "status.json").write_text(json.dumps({"latest_version": len(texts), "approved": False}, indent=2), encoding="utf-8")
    return out


def approve(project: str, approver: str) -> Path:
    out = OUTPUT / project
    status = json.loads((out / "status.json").read_text(encoding="utf-8"))
    v = status["latest_version"]
    draft = (out / f"proposal_v{v}_DRAFT.md").read_text(encoding="utf-8")
    final = draft.split("\n\n", 1)[1]
    client_copy = out / f"proposal_v{v}_FOR_CLIENT.md"
    client_copy.write_text(final, encoding="utf-8")
    status.update(approved=True, approved_by=approver, approved_at=datetime.now(timezone.utc).isoformat())
    (out / "status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    return client_copy
