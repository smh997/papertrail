import uuid
import chromadb
from app.ingest import embed_documents
import cohere
from app.config import settings
from pathlib import Path
from app.llm import chat

co = cohere.ClientV2(api_key=settings.cohere_api_key)
_CHROMA = Path(__file__).resolve().parent.parent / "chroma_db"
chroma_client = chromadb.PersistentClient(path=str(_CHROMA))

_FACTS = chroma_client.get_or_create_collection(name="facts", metadata={"hnsw:space": "cosine"})


def remember(user_id: str, facts: list[str]):
    """WRITE PATH: embed facts (search_document mode) and store them, scoped to user_id."""
    if not facts:
        return
    vectors = embed_documents(facts)
    _FACTS.upsert(
        ids=[str(uuid.uuid4()) for _ in facts],
        embeddings=vectors,
        documents=facts,
        metadatas=[{"user_id": user_id} for _ in facts]
    )


def recall(user_id: str, query: str, k: int = 5) -> list[str]:
    """READ PATH (the solo gate): this user's facts most relevant to query.
    The where-filter is the isolation boundary — user A never sees user B's facts."""
    qvec = co.embed(
            texts=[query],
            model="embed-english-v3.0",
            input_type="search_query",
            embedding_types=["float"]
        ).embeddings.float[0]
    res = _FACTS.query(
        query_embeddings=[qvec],
        n_results=k,
        where={"user_id": user_id}
    )
    return res["documents"][0]

async def extract_facts(exchange: list[dict]) -> list[str]:
    """Pull durable, user-specific facts from one exchange. [] if none."""
    transcripts = "\n".join([f"{msg['role']}: {msg['content']}" for msg in exchange])
    messages = [
        {"role": "system", "content":
            "Extract durable facts about the USER (identity, stable preferences). "
            "One fact per line, no numbering. If there are none, reply exactly: NONE."},
        {"role": "user", "content": transcripts}
    ]
    out = (await chat(messages)).strip()
    if not out or out == "NONE":
        return []
    return [ln.strip("-• ").strip() for ln in out.splitlines() if ln.strip()]