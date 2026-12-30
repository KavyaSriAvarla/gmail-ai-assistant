import logging
import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.rag import ask

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("gmail-ai-assistant")
logging.getLogger("httpx").setLevel(logging.WARNING)

# Gmail account that holds the mailbox (put GMAIL_ACCOUNT=you@gmail.com in .env)
GMAIL_ACCOUNT = os.getenv("GMAIL_ACCOUNT", "")
MAX_QUESTION_CHARS = 500
PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")

app = FastAPI(title="Gmail AI Assistant")


class Question(BaseModel):
    question: str


def gmail_link(email_id: str) -> str:
    if GMAIL_ACCOUNT:
        return f"https://mail.google.com/mail/?authuser={GMAIL_ACCOUNT}#all/{email_id}"
    return f"https://mail.google.com/mail/u/0/#all/{email_id}"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask_endpoint(body: Question):
    q = " ".join(body.question.split())
    if len(q) < 3:
        raise HTTPException(status_code=400, detail="Please type a longer question.")
    if len(q) > MAX_QUESTION_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Question is too long (max {MAX_QUESTION_CHARS} characters).",
        )

    start = time.time()
    try:
        answer, chunks = ask(q)
    except Exception:
        log.exception("ask failed")
        raise HTTPException(
            status_code=503,
            detail="The assistant is busy or unavailable right now. Please try again in a minute.",
        )

    sources, seen = [], set()
    for c in chunks:
        if c["email_id"] in seen:
            continue
        seen.add(c["email_id"])
        sources.append({
            "subject": c["subject"],
            "sender": c["sender"],
            "date": (c["email_date"] or "")[:10],
            "match": round(c["similarity"], 2),
            "link": gmail_link(c["email_id"]),
        })

    seconds = round(time.time() - start, 1)
    log.info("ask ok: question_chars=%d sources=%d seconds=%.1f", len(q), len(sources), seconds)
    return {"answer": answer, "sources": sources, "seconds": seconds}


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE