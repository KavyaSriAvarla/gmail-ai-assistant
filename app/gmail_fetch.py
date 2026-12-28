import base64
import time
from email.utils import parsedate_to_datetime
from bs4 import BeautifulSoup
from googleapiclient.errors import HttpError


def _decode(data):
    # Gmail sends the body in base64, so we turn it back into text
    data += "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")


def _collect(part, plain, html):
    # Emails can be nested in parts, so we walk through all of them
    mime = part.get("mimeType", "")
    data = part.get("body", {}).get("data")
    if data and mime == "text/plain":
        plain.append(_decode(data))
    elif data and mime == "text/html":
        html.append(_decode(data))
    for sub in part.get("parts", []):
        _collect(sub, plain, html)


def extract_body(payload):
    plain, html = [], []
    _collect(payload, plain, html)
    if "".join(plain).strip():
        text = "\n".join(plain)
    else:
        text = BeautifulSoup("\n".join(html), "html.parser").get_text(separator=" ")
    return " ".join(text.split())  # remove extra spaces and blank lines


def _get_message(service, mid):
    # If Gmail says "too many requests", wait and try again
    for attempt in range(8):
        try:
            return service.users().messages().get(
                userId="me", id=mid, format="full"
            ).execute()
        except HttpError as e:
            rate_limited = e.resp.status == 429 or "rateLimitExceeded" in str(e)
            if not rate_limited:
                raise
            wait = min(60, 10 * (attempt + 1))
            print(f"Gmail rate limit hit, waiting {wait}s then retrying...")
            time.sleep(wait)
    raise RuntimeError("Gmail kept rate limiting us. Try again in a few minutes.")


def fetch_emails(service, max_results=200,
query="in:inbox -category:promotions -category:social"):
    # Step 1: get the IDs of the emails
    ids = []
    request = service.users().messages().list(
        userId="me", q=query, maxResults=min(max_results, 500)
    )
    while request and len(ids) < max_results:
        response = request.execute()
        ids += [m["id"] for m in response.get("messages", [])]
        request = service.users().messages().list_next(request, response)
    ids = ids[:max_results]

    # Step 2: download each email and pull out the useful parts
    emails = []
    for i, mid in enumerate(ids, 1):
        msg = _get_message(service, mid)
        headers = {h["name"].lower(): h["value"] for h in msg["payload"]["headers"]}

        try:
            date = parsedate_to_datetime(headers.get("date", "")).isoformat()
        except Exception:
            date = None

        emails.append({
            "email_id": mid,
            "sender": headers.get("from", ""),
            "subject": headers.get("subject", "(no subject)"),
            "date": date,
            "body": extract_body(msg["payload"]),
        })

        time.sleep(0.4)  # small pause so we stay under Gmail's limit

        if i % 20 == 0:
            print(f"Fetched {i}/{len(ids)}")

    return emails