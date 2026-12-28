# Gmail AI Assistant

Ask questions about your own emails in plain English and get answers with the source emails shown. It is a RAG (retrieval-augmented generation) app.

## How it works

```
Gmail API -> clean + chunk -> Gemini embeddings -> Supabase (pgvector)
                                                         |
Question -> embed -> similarity search (top 5) -> Gemini answer + sources
```

- **Gmail API** (read-only scope): fetches inbox emails, skipping promotions and social
- **Chunking**: about 300 words per chunk with overlap, max 6 chunks per email
- **Embeddings**: Gemini `gemini-embedding-001`, 768 dimensions
- **Vector search**: Postgres + pgvector on Supabase, cosine similarity
- **Answering**: Gemini answers only from the retrieved emails, and says so when the answer is not there
- **Backend and UI**: FastAPI with a simple question page

## Safety choices

- Read-only Gmail access, so the app cannot send or delete mail
- Email text is treated as data in the prompt, never as instructions
- Secrets and email data are never committed (see `.gitignore`)

## Setup

1. Create a Google Cloud project, enable the Gmail API, create a **Desktop** OAuth client and save it as `credentials.json`
2. Create a Supabase project and run `schema.sql` in the SQL editor
3. Get a Gemini API key
4. Create `.env`:
   ```
   SUPABASE_URL=...
   SUPABASE_KEY=...
   GEMINI_API_KEY=...
   ```
5. Install and run:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   python run_refresh.py        # fetch and index recent emails
   uvicorn app.main:app --reload
   ```
6. Open http://127.0.0.1:8000

## API

- `GET /health` status check
- `POST /ask` body `{"question": "..."}` returns `{"answer": "...", "sources": [...]}`

## Evaluation

`eval_retrieval.py` runs question/expected-email pairs and reports the retrieval hit rate in the top 5.

Current result: **8/8 (100%) on a first set of 8 questions across 5 senders**. The set is small, so more cases are being added.

## Limits and next steps

- Search is by meaning, not by date, so "emails this week" needs a date filter (planned)
- Gmail login is in test mode, so the token expires about every 7 days
- Planned: `/index` endpoint, hybrid (keyword + vector) search, web login