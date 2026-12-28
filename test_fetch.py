import json
from app.gmail_auth import get_gmail_service
from app.gmail_fetch import fetch_emails

service = get_gmail_service()
emails = fetch_emails(service, max_results=50)

with open("emails.json", "w", encoding="utf-8") as f:
    json.dump(emails, f, ensure_ascii=False, indent=2)

print("Saved", len(emails), "emails to emails.json")
empty = sum(1 for e in emails if not e["body"])
print("Emails with empty body:", empty)