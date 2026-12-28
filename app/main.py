from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.rag import ask

app = FastAPI(title="Gmail AI Assistant")


class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask")
def ask_endpoint(body: Question):
    q = body.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Question is empty")
    answer, chunks = ask(q)

    sources, seen = [], set()
    for c in chunks:
        if c["email_id"] in seen:
            continue
        seen.add(c["email_id"])
        sources.append({
            "subject": c["subject"],
            "sender": c["sender"],
            "date": c["email_date"],
            "match": round(c["similarity"], 2),
        })
    return {"answer": answer, "sources": sources}


PAGE = """
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Gmail AI Assistant</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 16px; }
  input { width: 75%; padding: 10px; font-size: 16px; }
  button { padding: 10px 16px; font-size: 16px; cursor: pointer; }
  #answer { background: #f4f6f8; padding: 14px; border-radius: 8px; margin-top: 20px; white-space: pre-wrap; }
  li { margin: 6px 0; }
  small { color: #666; }
</style>
</head>
<body>
  <h1>Gmail AI Assistant</h1>
  <p><small>Ask about your emails. Answers come only from your indexed emails.</small></p>
  <input id="q" placeholder="e.g. Any emails about my hackathon?">
  <button id="go">Ask</button>
  <div id="answer" hidden></div>
  <h3 id="st" hidden>Sources</h3>
  <ul id="sources"></ul>
<script>
const q = document.getElementById("q");
const box = document.getElementById("answer");
const list = document.getElementById("sources");
const st = document.getElementById("st");

async function go() {
  if (!q.value.trim()) return;
  box.hidden = false; box.textContent = "Thinking...";
  list.innerHTML = ""; st.hidden = true;
  try {
    const r = await fetch("/ask", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question: q.value})
    });
    const d = await r.json();
    if (!r.ok) { box.textContent = "Error: " + (d.detail || r.status); return; }
    box.textContent = d.answer;
    st.hidden = d.sources.length === 0;
    d.sources.forEach(s => {
      const li = document.createElement("li");
      li.textContent = s.subject + " | " + s.sender + " | match " + s.match;
      list.appendChild(li);
    });
  } catch (e) { box.textContent = "Could not reach the server."; }
}
document.getElementById("go").onclick = go;
q.addEventListener("keydown", e => { if (e.key === "Enter") go(); });
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE