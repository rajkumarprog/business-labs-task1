"""Tests that run without the Knowledge Brain: its API is replaced by a fake HTTP transport."""

from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from scope import pipeline
from scope.agents import chunk_transcript, clarify, compare, listen, mentions
from scope.pipeline import build_scope


def fake_brain(known_titles: dict[str, str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        q = request.read().decode().lower()
        for word, title in known_titles.items():
            if word in q:
                return httpx.Response(200, json={"known": True, "answer": "...", "sources": [{"id": "1", "title": title, "url": "https://x.test"}]})
        return httpx.Response(200, json={"known": False, "answer": "", "sources": []})
    return httpx.Client(base_url="http://brain", transport=httpx.MockTransport(handler))


def test_whole_word_matching():
    assert mentions("we need a map", "map") and not mentions("our roadmap", "map")
    assert mentions("two events", "event") and not mentions("prevent fraud", "event")


def test_listener_reads_only_the_client_and_priorities():
    reqs = {r.key: r.priority for r in listen(
        "Consultant (A): We could add a map.\nClient (B): We need payments with Stripe. A mobile app maybe later.")}
    assert reqs == {"payments": "must", "mobile_app": "later"}


def test_drop_in_a_later_meeting_removes_it():
    reqs = listen("Client (B): We want a job board.\n\nClient (B): Drop the job board, we do not need it.")
    assert reqs == []


def test_long_transcripts_are_chunked_with_overlap():
    chunks = chunk_transcript(" ".join(str(i) for i in range(3000)), size=1000, overlap=100)
    assert len(chunks) == 4 and chunks[1].split()[0] == "900"


def test_clarifier_asks_about_vague_words_and_missing_budget():
    qs = clarify("Client (B): Make the search better.", [])
    assert any("better" in q for q in qs) and any("budget" in q for q in qs)


def test_existing_setting_is_cheaper_than_custom():
    with_setting = build_scope("p", ["Client (B): We need to import our spreadsheet."], 1, client=fake_brain({"import": "How To Import Members Via CSV File"}))
    without = build_scope("p", ["Client (B): We need to import our spreadsheet."], 1, client=fake_brain({}))
    assert with_setting.tasks[0].kind == "config" and without.tasks[0].kind == "custom"
    assert with_setting.total_hours < without.total_hours


def test_change_report_flags_new_work_as_extra():
    brain = fake_brain({})
    v1 = build_scope("p", ["Client (B): We need a map."], 1, client=brain)
    v2 = build_scope("p", ["Client (B): We need a map.", "Client (B): We also want a job board."], 2, client=brain)
    report = compare(v1, v2)
    assert report.added == ["Job board"] and report.extra_to_quote[0].startswith("Job board")


def test_approval_screen_releases_client_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "OUTPUT", tmp_path)
    from scope import web
    monkeypatch.setattr(web, "OUTPUT", tmp_path)
    t = tmp_path / "m.txt"
    t.write_text("Client (B): We need a map.", encoding="utf-8")
    monkeypatch.setattr("scope.agents.check_product", lambda reqs, client=None: [])
    monkeypatch.setattr(pipeline, "check_product", lambda reqs, client=None: [])
    out = pipeline.run("demo", [t])
    assert not list(out.glob("*FOR_CLIENT*"))
    client = TestClient(web.app)
    assert "Draft, not sent" in client.get("/p/demo").text
    client.post("/p/demo/approve", data={"by": "Rajkumar"})
    assert (out / "proposal_v1_FOR_CLIENT.md").exists()
