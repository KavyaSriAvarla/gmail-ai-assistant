import logging
import os
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.rag import ask

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("gmail-ai-assistant")

# Which signed-in Google account in your browser holds the mailbox (0 = first)
GMAIL_USER_INDEX = os.getenv("GMAIL_USER_INDEX", "0")
MAX_QUESTION_CHARS = 500

app = FastAPI(title="Gmail AI Assistant")


class Question(BaseModel):
    question: str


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
            "link": f"https://mail.google.com/mail/u/{GMAIL_USER_INDEX}/#all/{c['email_id']}",
        })

    seconds = round(time.time() - start, 1)
    log.info("ask ok: question_chars=%d sources=%d seconds=%.1f", len(q), len(sources), seconds)
    return {"answer": answer, "sources": sources, "seconds": seconds}


PAGE = """
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gmail AI Assistant</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 720px; margin: 32px auto; padding: 0 16px; color: #1f2933; }
  .row { display: flex; gap: 8px; }
  input { flex: 1; padding: 10px; font-size: 16px; }
  button { padding: 10px 16px; font-size: 16px; cursor: pointer; }
  button:disabled { opacity: 0.6; cursor: not-allowed; }
  #answer { background: #f4f6f8; padding: 14px; border-radius: 8px; margin-top: 20px; white-space: pre-wrap; }
  #meta { color: #667; font-size: 13px; margin-top: 6px; }
  li { margin: 8px 0; }
  .sub { color: #667; font-size: 13px; }
  small { color: #667; }
</style>
</head>
<body>
  <h1>Gmail AI Assistant</h1>
  <p><small>Ask about your emails. Answers come only from your indexed emails.</small></p>
  <div class="row">
    <input id="q" maxlength="500" placeholder="e.g. Any emails about my hackathon?">
    <button id="go">Ask</button>
  </div>
  <div id="answer" hidden></div>
  <div id="meta"></div>
  <h3 id="st" hidden>Sources</h3>
  <ul id="sources"></ul>
<script>
const q = document.getElementById("q");
const btn = document.getElementById("go");
const box = document.getElementById("answer");
const meta = document.getElementById("meta");
const list = document.getElementById("sources");
const st = document.getElementById("st");

async function go() {
  const text = q.value.trim();
  if (!text) return;
  btn.disabled = true; btn.textContent = "Thinking...";
  box.hidden = false; box.textContent = "Searching your emails...";
  list.innerHTML = ""; st.hidden = true; meta.textContent = "";
  try {
    const r = await fetch("/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: text})
    });
    let d = {};
    try { d = await r.json(); } catch (e) {}
    if (!r.ok) {
      box.textContent = typeof d.detail === "string" ? d.detail : "Something went wrong (code " + r.status + ").";
      return;
    }
    box.textContent = d.answer;
    meta.textContent = "Answered in " + d.seconds + "s";
    st.hidden = d.sources.length === 0;
    d.sources.forEach(s => {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.textContent = s.subject;
      a.href = s.link;
      a.target = "_blank";
      a.rel = "noopener";
      li.appendChild(a);
      const sub = document.createElement("div");
      sub.className = "sub";
      sub.textContent = s.sender + (s.date ? " | " + s.date : "") + " | match " + s.match;
      li.appendChild(sub);
      list.appendChild(li);
    });
  } catch (e) {
    box.textContent = "Could not reach the server. Is it running?";
  } finally {
    btn.disabled = false; btn.textContent = "Ask";
  }
}
btn.onclick = go;
q.addEventListener("keydown", e => { if (e.key === "Enter") go(); });
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE