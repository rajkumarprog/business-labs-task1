"""A one-page review screen: pick a project, read the scope, the changes and the draft proposal, then approve."""

from __future__ import annotations

import html
import json

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from .pipeline import OUTPUT, approve

app = FastAPI(title="Meeting to Scope of Work")

STYLE = """<style>body{font-family:system-ui,sans-serif;max-width:980px;margin:20px auto;color:#1d2433;padding:0 16px}
pre{white-space:pre-wrap;background:#f6f7f9;padding:14px;border-radius:8px;border:1px solid #dde1e8}
.ok{color:#137333}.warn{color:#b06000}button{padding:8px 14px;border:0;border-radius:6px;background:#2d5bff;color:#fff}</style>"""


def _projects() -> list[str]:
    return sorted(p.name for p in OUTPUT.iterdir() if p.is_dir()) if OUTPUT.exists() else []


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    items = "".join(f'<li><a href="/p/{html.escape(n)}">{html.escape(n)}</a></li>' for n in _projects())
    return f"{STYLE}<h1>Meeting to Scope of Work</h1><p>Projects made from meeting transcripts:</p><ul>{items or '<li>none yet</li>'}</ul>"


@app.get("/p/{name}", response_class=HTMLResponse)
def project(name: str) -> str:
    out = OUTPUT / name
    if name not in _projects():
        raise HTTPException(404, "No such project")
    status = json.loads((out / "status.json").read_text(encoding="utf-8"))
    v = status["latest_version"]
    parts = [f"{STYLE}<p><a href='/'>← projects</a></p><h1>{html.escape(name)}</h1>"]
    if status.get("approved"):
        parts.append(f"<p class='ok'>Approved by {html.escape(str(status.get('approved_by')))}. Client copy: proposal_v{v}_FOR_CLIENT.md</p>")
    else:
        parts.append(f"<form method='post' action='/p/{html.escape(name)}/approve'><p class='warn'>Draft, not sent to the client.</p>"
                     "Your name: <input name='by' required> <button>Approve and release proposal</button></form>")
    for f in [f"changes_v{v}.md", f"scope_v{v}.md", f"proposal_v{v}_DRAFT.md"]:
        path = out / f
        if path.exists():
            parts.append(f"<h2>{f}</h2><pre>{html.escape(path.read_text(encoding='utf-8'))}</pre>")
    return "".join(parts)


@app.post("/p/{name}/approve")
def approve_project(name: str, by: str = Form(..., min_length=2, max_length=80)) -> RedirectResponse:
    if name not in _projects():
        raise HTTPException(404, "No such project")
    approve(name, by)
    return RedirectResponse(f"/p/{name}", status_code=303)
