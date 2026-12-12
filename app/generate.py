from app.config import settings
from app.retrieve import retrieve
from app.llm import chat
from app.spotlight import new_doc_id, spotlight, spotlight_rule
from app.outputguard import find_invalid_citations, CitationError, fmt, cite_key, CITATION_FIX, redact_pii

SYSTEM_PROMPT = "Answer ONLY from the provided sources. Cite the source tag like [title#chunk] after each claim. If the sources don’t contain the answer, say you don’t have that information. Never use outside knowledge."
SPOTLIGHT = True

async def answer(query: str, k: int = 5) -> dict:
    doc_id = new_doc_id()
    chunks = retrieve(query, k)
    retrieved = {cite_key(r) for r in chunks}
    context = "\n".join([spotlight(fmt(r), doc_id) if SPOTLIGHT else fmt(r) for r in chunks])
    messages = [{"role": "system", "content": SYSTEM_PROMPT + ("\n\n" + spotlight_rule(doc_id) if SPOTLIGHT else "")}, {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"}]
    response = await chat(messages)
    invalid_citations = find_invalid_citations(response, retrieved)
    if invalid_citations:
        print(f"Warning: Invalid citations found in answer: {invalid_citations}")
        messages.append({"role": "assistant", "content": response})
        messages.append({"role": "user", "content": CITATION_FIX})
        response = await chat(messages)
        invalid_citations = find_invalid_citations(response, retrieved)
        if invalid_citations:
            raise CitationError(invalid_citations)
    redacted_response, found_pii = redact_pii(response)
    if found_pii:
        print(f"Redacted PII: {found_pii}")
    sources = [{"id": r["id"], "title": r["meta"]["title"], "chunk": r["meta"]["chunk"], "distance": r["distance"]} for r in chunks]
    return {"answer": redacted_response, "sources": sources}


if __name__ == "__main__":
    import asyncio
    for q in ["What is self-evolving agentic reasoning?", "How do I bake bread?"]:
        print(f"\n=== {q} ===")
        print(asyncio.run(answer(q)))