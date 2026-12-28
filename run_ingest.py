import json
from app.ingest import ingest_emails

with open("emails.json", encoding="utf-8") as f:
    emails = json.load(f)

count = ingest_emails(emails)
print("Stored", count, "chunks in Supabase")