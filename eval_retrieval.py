import json
from app.rag import retrieve

with open("eval_cases.json", encoding="utf-8") as f:
    cases = json.load(f)

hits = 0
for i, c in enumerate(cases, 1):
    chunks = retrieve(c["question"], k=5)
    text = " ".join(ch["subject"] + " " + ch["sender"] for ch in chunks).lower()
    found = c["expect"].lower() in text
    hits += found
    print(f"{i:2}. {'HIT ' if found else 'MISS'}  {c['question']}")

print(f"\nRetrieval hit rate @5: {hits}/{len(cases)} = {hits / len(cases):.0%}")