from app.gmail_auth import get_gmail_service
from app.gmail_fetch import fetch_emails
from app.ingest import ingest_emails

QUERY = (
    "in:inbox -category:promotions -category:social "
    "-from:glassdoor.com -from:unstop.news -from:naukri.com newer_than:60d"
)

service = get_gmail_service()
emails = fetch_emails(service, max_results=200, query=QUERY)
print("Fetched", len(emails), "emails")

emails = [e for e in emails if e["body"]]  # skip emails with no text
count = ingest_emails(emails)
print("Stored", count, "chunks in Supabase")