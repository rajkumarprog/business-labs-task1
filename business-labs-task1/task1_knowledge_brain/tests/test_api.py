"""End-to-end API tests on the shipped snapshot."""

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from brain.api import create_app

SNAPSHOT = Path(__file__).resolve().parent.parent / "snapshot" / "snapshot_articles.json"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("BRAIN_USE_CLAUDE", "0")  # tests never call a paid API
    shutil.copy(SNAPSHOT, tmp_path / "articles.json")
    return TestClient(create_app(tmp_path))


def test_health(client: TestClient) -> None:
    assert client.get("/health").json()["articles"] == 18


def test_answer_has_sources(client: TestClient) -> None:
    res = client.post("/ask", json={"question": "How do I refund a payment to a member?"}).json()
    assert res["known"] is True
    assert res["sources"][0]["id"] == "5000674165"
    assert "Refund Payment" in res["answer"]
    assert res["images"], "screenshots of the top article are returned"


def test_unknown_question_goes_to_expert_and_answer_flows_back(client: TestClient) -> None:
    question = "Does Brilliant Directories support Bitcoin payouts to members?"
    res = client.post("/ask", json={"question": question}).json()
    assert res["known"] is False
    task_id = res["expert_task_id"]
    assert [t["id"] for t in client.get("/expert-tasks").json()] == [task_id]

    done = client.post(f"/expert-tasks/{task_id}/answer", json={"answer": "No. Bitcoin payouts are not supported.", "expert_name": "Asha"})
    assert done.status_code == 200
    again = client.post("/ask", json={"question": question}).json()
    assert again["known"] is True
    assert again["sources"][0]["id"] == f"expert-{task_id}"
    assert client.get("/expert-tasks").json() == []


def test_bad_input_is_rejected(client: TestClient) -> None:
    assert client.post("/ask", json={"question": ""}).status_code == 422
    assert client.post("/ask", json={"question": "x" * 2000}).status_code == 422
    assert client.get("/articles/nope").status_code == 404
