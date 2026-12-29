# 📬 Gmail AI Assistant

> Ask your inbox questions in plain English. Get answers grounded in your own emails, with the source emails shown.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688)
![Supabase](https://img.shields.io/badge/Supabase-pgvector-3ECF8E)
![Gemini](https://img.shields.io/badge/Gemini-embeddings%20%2B%20LLM-8E75B2)
![Tests](https://img.shields.io/badge/tests-10%20passing-brightgreen)

![Ask page](docs/ask-page.png)

## Overview

Keyword search in Gmail fails when you don't remember the exact words. This app turns your recent emails into vector embeddings and answers questions with **RAG (retrieval-augmented generation)**: it finds the most relevant emails by meaning, gives only those to an LLM, and returns the answer together with the emails it used.

If the answer is not in your emails, it says so instead of guessing.

**Highlights**

- Semantic search over your own emails, with sender, subject and date in the results
- Answers grounded in retrieved emails only, with clickable links back to Gmail
- Read-only Gmail access, so the app can never send or delete mail
- Resilient LLM calls: falls back to another Gemini model when one is busy
- Input validation, clean error messages and privacy-conscious logging
- 10 automated tests plus a retrieval evaluation script

## Architecture

```mermaid
flowchart LR
  subgraph Ingestion["Ingestion (run_refresh.py)"]
    G["Gmail API<br/>read-only scope"] --> F["Fetch and clean<br/>HTML to text"]
    F --> C["Chunk<br/>300 words, 50 overlap"]
    C --> E1["Gemini embeddings<br/>768 dimensions"]
    E1 --> DB[("Supabase Postgres<br/>pgvector")]
  end

  subgraph Query["Query (FastAPI)"]
    U["User question"] --> API["POST /ask<br/>validation and logging"]
    API --> E2["Embed question"]
    E2 --> S["Cosine similarity<br/>top 5 chunks"]
    DB --> S
    S --> P["Grounded prompt<br/>excerpts only"]
    P --> L["Gemini LLM<br/>model fallback"]
    L --> R["Answer, sources, timing"]
  end
```

### Pipeline in detail

| Stage | What happens | Where |
|---|---|---|
| Fetch | Pulls inbox emails with the Gmail API (read-only), skips Promotions and Social, retries when Gmail rate-limits | `app/gmail_fetch.py` |
| Clean | Uses the plain-text part, or converts HTML to text with BeautifulSoup, and collapses whitespace | `app/gmail_fetch.py` |
| Chunk | 300-word windows with 50-word overlap, max 6 per email. Each chunk starts with From, Subject and Date, so sender and subject are searchable | `app/ingest.py` |
| Embed | `gemini-embedding-001` at 768 dimensions, batched with backoff. Separate task types for documents and queries | `app/ingest.py` |
| Store | Upsert into `email_chunks` on `(email_id, chunk_index)`, so re-indexing never creates duplicates | `app/ingest.py` |
| Retrieve | SQL function `match_email_chunks`: cosine similarity, top 5 | `schema.sql` |
| Generate | The prompt allows only the retrieved excerpts, treats them as data and not instructions, and requires "I couldn't find that" when the answer is missing. Tries several Gemini models in order | `app/rag.py` |
| Respond | Answer plus de-duplicated sources (subject, sender, date, similarity, Gmail link) and response time | `app/main.py` |

## Tech stack

| Layer | Choice |
|---|---|
| Language and API | Python, FastAPI, Pydantic |
| Email source | Gmail API (OAuth, read-only) |
| Embeddings and LLM | Google Gemini |
| Vector database | Supabase Postgres with pgvector |
| Testing | pytest, FastAPI TestClient |

## Design decisions

- **Read-only Gmail scope**: the app can read mail but never send or delete anything.
- **pgvector inside Postgres**: one database for metadata and vectors, with no extra vector service to run.
- **768 dimensions**: smaller vectors mean less storage and faster search for a personal mailbox.
- **Different embedding task types** for documents and queries, which improves matching.
- **Metadata inside every chunk**: sender, subject and date are part of the embedded text.
- **Idempotent indexing**: upsert on `(email_id, chunk_index)` makes re-runs safe.
- **Resilient generation**: a model fallback list means one busy model doesn't break the answer.
- **Prompt-injection mitigation**: email text is placed in the prompt as quoted data and the model is told never to follow instructions found in it. This reduces the risk but is not a complete defence.
- **Privacy-conscious logging**: logs record timing and counts, never the question text or email content.

## Quick start

1. Create a Google Cloud project, enable the Gmail API, create a **Desktop** OAuth client and save it as `credentials.json`
2. Create a Supabase project and run `schema.sql` in the SQL editor
3. Get a Gemini API key
4. Copy `.env.example` to `.env` and fill in the values
5. Install and run:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python run_refresh.py          # fetch and index recent emails
uvicorn app.main:app --reload
```

6. Open http://127.0.0.1:8000 (question page) or http://127.0.0.1:8000/docs (API docs)

## API

| Method | Path | Description |
|---|---|---|
| GET | `/` | Question page |
| GET | `/health` | Status check |
| POST | `/ask` | Body `{"question": "..."}` returns `{"answer": "...", "sources": [...], "seconds": 4.2}` |

Errors: `400` for questions shorter than 3 or longer than 500 characters, `422` for a missing field, `503` when the LLM is unavailable.

## Testing and evaluation

**Automated tests**

```
python -m pytest -q
```

10 tests cover the API (health check, valid questions, too-short and too-long input, missing fields, backend failure returning a clean 503, empty search results) and the chunking logic. Gemini and Supabase are replaced with fakes, so the suite runs in seconds and needs no network.

**Retrieval evaluation**

```
python eval_retrieval.py
```

Each case is a question plus a word that must appear in the subject or sender of the correct email. The script checks whether that email appears in the top 5 retrieved results.

**Result: 8/8 (100%) hit rate at 5** on a first set of 8 questions across 5 different senders, including questions that don't reuse the subject's words. The set is small, so the next step is a larger set and answer-quality checks.

## Project structure

```
app/
  gmail_auth.py     OAuth login (read-only), token cache
  gmail_fetch.py    fetch emails, clean text, rate-limit retry
  ingest.py         chunking, embeddings, storage
  rag.py            retrieval and grounded answer generation
  main.py           FastAPI app and question page
tests/              automated tests (pytest)
docs/               screenshots
run_refresh.py      fetch and index recent emails
eval_retrieval.py   retrieval evaluation
schema.sql          database table and search function
```

## Security and privacy

- Secrets (`.env`, `credentials.json`, `token.json`) and email data are never committed
- Gmail access is read-only
- Row Level Security is enabled on the database, and the backend uses a server-side key
- Built for a single user running it locally

## Known limitations and roadmap

| Area | Today | Planned |
|---|---|---|
| Date and sender questions | Search is by meaning only, so "emails this week" doesn't work | Date and sender filters |
| Search quality | Vector search only | Hybrid (keyword plus vector) search |
| Indexing | Re-embeds all fetched emails, with no duplicates | Index only new emails |
| Evaluation | 8 retrieval cases, 10 unit and API tests | Larger evaluation set and answer-quality checks |
| Gmail login | Test-mode token expires about every 7 days | Web OAuth login |
| Access control | None, because it runs locally | Authentication and rate limiting before any public deployment |
| Conversation | Each question is independent | Follow-up questions with history |
| Deployment | Local only | Hosted demo |