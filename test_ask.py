from app.rag import ask

print("Ask about your emails (type 'quit' to stop)")
while True:
    question = input("\nQuestion: ").strip()
    if question.lower() in ("quit", "exit", ""):
        break
    answer, chunks = ask(question)
    print("\nAnswer:", answer)

    print("\nSources:")
    seen = set()
    for c in chunks:
        if c["email_id"] in seen:
            continue
        seen.add(c["email_id"])
        print(f"- {c['subject']} | {c['sender']} | match {c['similarity']:.2f}")