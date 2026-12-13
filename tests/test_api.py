import json

import pytest
from fastapi.testclient import TestClient

from app import llm, main, qa


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


def fake_model(reply: dict):
    return lambda system, user: json.dumps(reply)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_answer_quote_is_repaired(client, monkeypatch):
    monkeypatch.setattr(llm, "complete", fake_model({
        "answered": True, "answer": "10 working days at full pay.",
        "citations": [{"doc_id": "08_parental_leave_policy", "section": "1",
                       "quote": "Fathers and partners receive 10 working days of paternity leave at full pay."}]}))
    r = client.post("/ask", json={"question": "How much paternity leave do I get?"})
    body = r.json()
    assert r.status_code == 200
    assert body["question"] == "How much paternity leave do I get?"
    assert body["answered"] is True
    assert body["citations"][0]["section"] == "2"
    assert "**10 working days**" in body["citations"][0]["quote"]


def test_made_up_quote_becomes_refusal(client, monkeypatch):
    monkeypatch.setattr(llm, "complete", fake_model({
        "answered": True, "answer": "Dogs are allowed on Fridays.",
        "citations": [{"doc_id": "03_remote_and_hybrid_work_policy", "section": "1",
                       "quote": "Dogs are welcome in the office on Fridays."}]}))
    body = client.post("/ask", json={"question": "Can I bring my dog?"}).json()
    assert body == {"question": "Can I bring my dog?", "answered": False,
                    "answer": qa.REFUSAL, "citations": []}


def test_refusal_has_empty_citations(client, monkeypatch):
    monkeypatch.setattr(llm, "complete", fake_model({"answered": False, "answer": "", "citations": []}))
    body = client.post("/ask", json={"question": "What is the pension contribution?"}).json()
    assert body["answered"] is False
    assert body["citations"] == []


@pytest.mark.parametrize("payload", [{}, {"question": ""}, {"question": "   "},
                                     {"question": "x" * 1001}, {"question": 5}])
def test_bad_input_returns_422(client, payload):
    r = client.post("/ask", json=payload)
    assert r.status_code == 422
    assert "error" in r.json()


def test_model_failure_returns_500(client, monkeypatch):
    def broken(system, user):
        raise llm.LLMError("provider down")

    monkeypatch.setattr(llm, "complete", broken)
    r = client.post("/ask", json={"question": "How much paternity leave do I get?"})
    assert r.status_code == 500
    assert "error" in r.json()
