from app.config import settings
from app.retrieve import retrieve
from app.llm import chat

SYSTEM_PROMPT = "Answer ONLY from the provided sources. Cite the source tag like [survey#16] after each claim. If the sources don’t contain the answer, say you don’t have that information. Never use outside knowledge."

async def answer(query: str, k: int = 5) -> dict:
    retrieved_chunks = retrieve(query, k)
    context = "\n".join([f"[{r['meta']['title']}#{r['meta']['chunk']}] {r['text']}" for r in retrieved_chunks])
    history = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"}]
    response = await chat(history)
    sources = [{"id": r["id"], "title": r["meta"]["title"], "chunk": r["meta"]["chunk"], "distance": r["distance"]} for r in retrieved_chunks]
    return {"answer": response, "sources": sources}


if __name__ == "__main__":
    import asyncio
    for q in ["What is self-evolving agentic reasoning?", "How do I bake bread?"]:
        print(f"\n=== {q} ===")
        print(asyncio.run(answer(q)))