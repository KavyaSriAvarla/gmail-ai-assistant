import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from supabase import create_client

load_dotenv()

EMBED_MODEL = "gemini-embedding-001"
EMBED_DIM = 768  # must match vector(768) in the table

gemini = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))


def chunk_text(text, size=300, overlap=50):
    # Split a long email into pieces of ~300 words that overlap a little
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        chunks.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
        start += size - overlap
    return chunks


def embed_texts(texts, task_type="RETRIEVAL_DOCUMENT"):
    # Turn text into lists of numbers, 20 texts at a time
    vectors = []
    for i in range(0, len(texts), 20):
        batch = texts[i:i + 20]
        for attempt in range(6):
            try:
                res = gemini.models.embed_content(
                    model=EMBED_MODEL,
                    contents=batch,
                    config=types.EmbedContentConfig(
                        task_type=task_type,
                        output_dimensionality=EMBED_DIM,
                    ),
                )
                vectors += [e.values for e in res.embeddings]
                break
            except Exception as e:
                msg = str(e)
                if any(k in msg for k in ("NOT_FOUND", "INVALID_ARGUMENT", "API_KEY")):
                    raise  # a real mistake, retrying will not help
                wait = 15 * (attempt + 1)
                print(f"Gemini is busy, waiting {wait}s then retrying...")
                time.sleep(wait)
        else:
            raise RuntimeError("Gemini kept failing. Try again in a few minutes.")
        time.sleep(1)
    return vectors


def ingest_emails(emails):
    records = []
    for e in emails:
        header = f"From: {e['sender']}\nSubject: {e['subject']}\nDate: {e['date']}\n\n"
        pieces = chunk_text(e["body"])[:6] or [""]  # max 6 chunks per email
        for idx, piece in enumerate(pieces):
            records.append({
                "email_id": e["email_id"],
                "chunk_index": idx,
                "sender": e["sender"],
                "subject": e["subject"],
                "email_date": e["date"],
                "content": header + piece,
            })

    print(f"Embedding {len(records)} chunks from {len(emails)} emails...")
    vectors = embed_texts([r["content"] for r in records])
    for r, v in zip(records, vectors):
        r["embedding"] = v

    for i in range(0, len(records), 50):
        supabase.table("email_chunks").upsert(
            records[i:i + 50], on_conflict="email_id,chunk_index"
        ).execute()
    return len(records)