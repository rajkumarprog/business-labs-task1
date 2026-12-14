"""The agent team. Each agent has one job and passes a typed object to the next.

    Listener      transcript chunks  -> requirements (with the client's own words)
    Clarifier     requirements + text -> questions a senior consultant would ask
    ProductExpert requirements       -> "is there already a setting for this?" (calls Task 1's Knowledge Brain API)
    Estimator     requirements + checks -> task list with hours
    Reviewer      scope              -> sanity checks, contingency, warnings
    ChangeTracker old scope + new scope -> what changed, what is new, what must be quoted extra
    ProposalWriter scope             -> client-ready proposal (only released after a human approves)

They are plain functions on purpose: easy to test, easy to swap one for a Claude-backed version.
"""

from __future__ import annotations

import os
import re

import httpx

from .catalogue import BY_KEY, CATALOGUE, VAGUE
from .models import ChangeReport, ProductCheck, Requirement, Scope, Task

BRAIN_URL = os.getenv("BRAIN_URL", "http://127.0.0.1:8000")
CHUNK_WORDS = 1200  # long transcripts are read in overlapping pieces of this size
OVERLAP_WORDS = 150

DROP_WORDS = ("drop the", "don't need", "do not need", "forget the", "remove the", "no longer need", "skip the", "not needed")
LATER_WORDS = ("maybe later", "phase two", "phase 2", "next year", "not now", "later on")
REQUEST_HINTS = ("need", "want", "has to", "have to", "would like", "should", "must", "can it", "could it", "can we", "could we", "also", "add", "keep")


def chunk_transcript(text: str, size: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[str]:
    """Split a long transcript into overlapping word windows so nothing said at a boundary is lost."""
    words = text.split()
    if len(words) <= size:
        return [text]
    chunks, start = [], 0
    while start < len(words):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
        start += size - overlap
    return chunks


def client_lines(text: str) -> list[str]:
    """Only what the client says counts as a request. Lines look like 'Client (Olga): ...'."""
    lines = []
    for raw in re.split(r"\n+|(?=\b(?:Client|Consultant)\b[^:]{0,30}:)", text):
        line = raw.strip()
        if re.match(r"^Client\b[^:]{0,30}:", line):
            lines.append(line.split(":", 1)[1].strip())
    return lines


# ---------------------------------------------------------------- Listener
def mentions(text: str, keyword: str) -> bool:
    """Whole-word match that allows a plural: 'event' matches 'events' but not 'prevent'; 'map' not 'roadmap'."""
    return re.search(rf"\b{re.escape(keyword)}(s|es)?\b", text) is not None


def listen(transcript: str) -> list[Requirement]:
    found: dict[str, Requirement] = {}
    dropped: set[str] = set()
    for chunk in chunk_transcript(transcript):
        for line in client_lines(chunk):
            low = line.lower()
            # A line can mention several features ("payments and a map"), so look at each clause.
            for clause in re.split(r"[.;!?]|\bbut\b", low):
                if not clause.strip():
                    continue
                for f in CATALOGUE:
                    if not any(mentions(clause, k) for k in f.keywords):
                        continue
                    if any(w in clause for w in DROP_WORDS):
                        dropped.add(f.key)
                        found.pop(f.key, None)
                        continue
                    if not any(h in clause for h in REQUEST_HINTS) and f.key not in found:
                        # Mentioned, not asked for ("we saw a map on another site"). Still record it as nice-to-have.
                        priority = "nice"
                    else:
                        priority = "must"
                    if any(w in clause for w in LATER_WORDS):
                        priority = "later"
                    dropped.discard(f.key)
                    existing = found.get(f.key)
                    detail = clause.strip()
                    if existing:
                        # The latest thing the client said about a feature wins, but keep 'must' over 'nice'.
                        if priority == "nice" and existing.priority == "must":
                            priority = "must"
                        existing.detail, existing.priority, existing.quote = detail, priority, line
                    else:
                        found[f.key] = Requirement(key=f.key, title=f.title, quote=line, detail=detail, priority=priority)
    return list(found.values())


# ---------------------------------------------------------------- Clarifier
def clarify(transcript: str, reqs: list[Requirement]) -> list[str]:
    questions: list[str] = []
    text = " ".join(client_lines(transcript)).lower()
    vague_text = text.replace("coming soon", "")
    for word, q in VAGUE.items():
        if re.search(rf"\b{word}\b", vague_text) and q not in questions:
            questions.append(q)
    keys = {r.key for r in reqs}
    if "payments" in keys and "membership_plans" not in keys:
        questions.append("What will members pay for: a yearly membership, featured listings, or both?")
    if "member_import" in keys:
        questions.append("Can you send a sample of the spreadsheet so we can check the columns before we quote the import?")
    if "multilingual" in keys:
        questions.append("Should every page be in both languages, or only public listings?")
    if not re.search(r"\b(launch|deadline|by (january|february|march|april|may|june|july|august|september|october|november|december))\b", text):
        questions.append("Is there a fixed launch date?")
    if not re.search(r"budget|₹|\$|€|rupees|euros", text):
        questions.append("What budget range do you have in mind?")
    return questions


# ---------------------------------------------------------------- Product expert (calls Task 1)
def check_product(reqs: list[Requirement], client: httpx.Client | None = None) -> list[ProductCheck]:
    """Ask the Knowledge Brain whether the product already has a setting for each request.
    A setting costs the client a few hours of configuration instead of days of custom code."""
    own = client is None
    http = client or httpx.Client(base_url=BRAIN_URL, timeout=8.0)
    checks: list[ProductCheck] = []
    try:
        for r in reqs:
            f = BY_KEY[r.key]
            if f.config_hours is None or not f.brain_question:
                checks.append(ProductCheck(key=r.key, existing_setting=False, note="needs custom work"))
                continue
            try:
                data = http.post("/ask", json={"question": f.brain_question}).json()
            except (httpx.HTTPError, ValueError):
                checks.append(ProductCheck(key=r.key, existing_setting=False, note="Knowledge Brain unreachable; estimated as custom to be safe"))
                continue
            src = (data.get("sources") or [{}])[0]
            title = str(src.get("title", ""))
            ok = bool(data.get("known")) and any(w in title.lower() for w in f.source_words)
            checks.append(ProductCheck(
                key=r.key, existing_setting=ok, source_title=title if ok else "", source_url=str(src.get("url", "")) if ok else "",
                note="product setting covers this" if ok else "no help article found; estimated as custom",
            ))
    finally:
        if own:
            http.close()
    return checks


# ---------------------------------------------------------------- Estimator
def estimate(reqs: list[Requirement], checks: list[ProductCheck]) -> tuple[list[Task], list[str]]:
    by_key = {c.key: c for c in checks}
    tasks: list[Task] = []
    out_of_scope: list[str] = []
    for r in reqs:
        f = BY_KEY[r.key]
        if r.priority == "later":
            out_of_scope.append(f"{f.title} (client said later)")
            continue
        c = by_key.get(r.key)
        if c and c.existing_setting and f.config_hours is not None:
            tasks.append(Task(key=r.key, title=f"Configure: {f.title}", hours=f.config_hours, kind="config"))
        else:
            tasks.append(Task(key=r.key, title=f"Build: {f.title}", hours=f.custom_hours, kind="custom"))
    if tasks:
        tasks.append(Task(key="qa", title="Testing and launch checklist", hours=round(0.15 * sum(t.hours for t in tasks), 1), kind="custom"))
        tasks.append(Task(key="pm", title="Project calls and handover", hours=4, kind="custom"))
    return tasks, out_of_scope


# ---------------------------------------------------------------- Reviewer
def review(scope: Scope) -> Scope:
    notes: list[str] = []
    total = round(sum(t.hours for t in scope.tasks), 1)
    custom = sum(t.hours for t in scope.tasks if t.kind == "custom")
    contingency = round(0.2 * custom, 1)
    if total > 150:
        notes.append(f"Large project ({total} h). Suggest splitting into two phases.")
    if any(t.key == "mobile_app" for t in scope.tasks):
        notes.append("A native mobile app is a separate project; check the client really needs it before launch.")
    if len(scope.questions) > 4:
        notes.append(f"{len(scope.questions)} open questions: the estimate may move by ±25% until they are answered.")
    for c in scope.checks:
        if "unreachable" in c.note:
            notes.append("The Knowledge Brain was unreachable, so some items may be over-estimated.")
            break
    scope.total_hours, scope.contingency_hours, scope.review_notes = total, contingency, notes
    return scope


# ---------------------------------------------------------------- Change tracker
def compare(old: Scope, new: Scope) -> ChangeReport:
    old_r = {r.key: r for r in old.requirements if r.priority != "later"}
    new_r = {r.key: r for r in new.requirements if r.priority != "later"}
    old_t = {t.key: t.hours for t in old.tasks}
    new_t = {t.key: t.hours for t in new.tasks}
    added = sorted(k for k in new_r if k not in old_r)
    # Anything the client mentioned before (even "later") and has now dropped counts as removed.
    removed = sorted(k for k in {r.key for r in old.requirements} if k not in {r.key for r in new.requirements})
    changed = sorted(k for k in new_r if k in old_r and (new_r[k].detail != old_r[k].detail or old_t.get(k) != new_t.get(k)))
    extra = [f"{BY_KEY[k].title}: {new_t.get(k, 0)} h" for k in added]
    return ChangeReport(
        added=[BY_KEY[k].title for k in added], removed=[BY_KEY[k].title for k in removed],
        changed=[BY_KEY[k].title for k in changed], extra_to_quote=extra,
        hours_before=old.total_hours, hours_after=new.total_hours,
    )
