from fastapi.testclient import TestClient

import app.main as main
from app.ingest import chunk_text

client = TestClient(main.app)

FAKE_CHUNKS = [
    {"email_id": "abc123", "subject": "Hello", "sender": "A <a@x.com>",
     "email_date": "2026-12-01T10:00:00+00:00", "similarity": 0.8},
    {"email_id": "abc123", "subject": "Hello", "sender": "A <a@x.com>",
     "email_date": "2026-12-01T10:00:00+00:00", "similarity": 0.7},
]


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_home_page_loads():
    r = client.get("/")
    assert r.status_code == 200
    assert "Gmail AI Assistant" in r.text


def test_ask_returns_answer_and_deduplicated_sources(monkeypatch):
    monkeypatch.setattr(main, "ask", lambda q: ("An answer", FAKE_CHUNKS))
    r = client.post("/ask", json={"question": "What is new?"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "An answer"
    assert len(body["sources"]) == 1
    assert body["sources"][0]["date"] == "2026-12-01"
    assert body["sources"][0]["link"].endswith("#all/abc123")


def test_ask_rejects_too_short_question():
    r = client.post("/ask", json={"question": "hi"})
    assert r.status_code == 400


def test_ask_rejects_too_long_question():
    r = client.post("/ask", json={"question": "x" * 501})
    assert r.status_code == 400


def test_ask_missing_field_is_422():
    r = client.post("/ask", json={})
    assert r.status_code == 422


def test_ask_handles_backend_failure(monkeypatch):
    def boom(q):
        raise RuntimeError("gemini down")

    monkeypatch.setattr(main, "ask", boom)
    r = client.post("/ask", json={"question": "anything here"})
    assert r.status_code == 503
    assert "try again" in r.json()["detail"].lower()


def test_ask_with_no_results(monkeypatch):
    monkeypatch.setattr(
        main, "ask", lambda q: ("I couldn't find anything relevant in your emails.", [])
    )
    r = client.post("/ask", json={"question": "something obscure"})
    assert r.status_code == 200
    assert r.json()["sources"] == []


def test_chunk_text_overlap_and_size():
    text = " ".join(f"w{i}" for i in range(650))
    chunks = chunk_text(text, size=300, overlap=50)
    assert len(chunks) == 3
    assert all(len(c.split()) <= 300 for c in chunks)
    assert chunks[0].split()[-50:] == chunks[1].split()[:50]


def test_chunk_text_empty():
    assert chunk_text("") == []