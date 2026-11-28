import uuid
import chromadb
from app.ingest import embed_documents
import cohere
from app.config import settings
from pathlib import Path
from app.llm import chat
from pydantic import BaseModel, ValidationError, ConfigDict, field_validator
import re
from app.structured import ask_structured

co = cohere.ClientV2(api_key=settings.cohere_api_key)
_CHROMA = Path(__file__).resolve().parent.parent / "chroma_db"
chroma_client = chromadb.PersistentClient(path=str(_CHROMA))

_FACTS = chroma_client.get_or_create_collection(name="facts", metadata={"hnsw:space": "cosine"})

DEDUP_DISTANCE = 0.15

FACTLIST_LIMIT = 10

SECRET_WORDS = ["password", "passcode", "secret", "pin", "api key", "token", "credit card", "ssn"]

EXTRACT_SYSTEM = "Extract durable facts about the USER. Each fact in third person, starting with 'User ' (example: 'User is vegetarian.'). Only lasting facts: preferences, background, goals. Never passwords, secret words, codes, PINs or account numbers. An empty list if there's nothing lasting. No first-person words (I, my, me). At most 10 facts, each under 200 characters."

class FactList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    facts: list[str]

    @field_validator("facts")
    @classmethod
    def check_rules(cls, facts):
        if len(facts) > FACTLIST_LIMIT:
            raise ValueError(f"At most {FACTLIST_LIMIT} facts allowed, got {len(facts)}")
        for i, f in enumerate(facts):
            if not f.startswith("User "):
                raise ValueError(f"Fact[{i}] must start with 'User ': {f!r}")
            if len(f) > 200:
                raise ValueError(f"facts[{i}] is longer than 200 characters")
            if re.search(r"\b(I|I'm|my|me)\b", f):
                raise ValueError(f"Fact[{i}] has first-person words: {f!r}")
        return facts

def is_secret(fact: str) -> bool:
    low = fact.lower()
    return bool(
        re.search(r"\b(password|passcode|secret|pin|token|ssn)\b", low)
        or re.search(r"\d{8,}", low)
        or re.search(r"api key|credit card", low)
    )

def remember(user_id: str, facts: list[str]):
    """WRITE PATH: embed facts (search_document mode) and store them, scoped to user_id."""
    if not facts:
        return
    vectors = embed_documents(facts)
    ids, vecs, docs, metas = [], [], [], []
    for fact, vec in zip(facts, vectors):
        res = _FACTS.query(query_embeddings=[vec], n_results=1, where={"user_id": user_id})
        nearest_fact = res["distances"][0]
        if nearest_fact and nearest_fact[0] < DEDUP_DISTANCE:
            print(f"skipping fact (too close to existing): {fact}")
            continue
        ids.append(str(uuid.uuid4()))
        vecs.append(vec)
        docs.append(fact)
        metas.append({"user_id": user_id})
    if ids:
        _FACTS.upsert(
            ids=ids,
            embeddings=vecs,
            documents=docs,
            metadatas=metas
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

async def extract_facts(user_msg: str, reply: str) -> list[str]:
    """Pull durable, user-specific facts from one exchange. [] if none."""
    convo = f"USER: {user_msg}, ASSISTANT: {reply}"
    messages = [{"role": "user", "content": f"Conversation: \n{convo}\n\nExtract the lasting facts about the user."}]
    res = await ask_structured(FactList, messages, EXTRACT_SYSTEM)
    return res.facts if res else []

async def store_facts(user_id: str, user_msg: str, reply: str):
    new_facts = await extract_facts(user_msg, reply)
    reviewed_facts = []
    for fact in new_facts: 
        if is_secret(fact):
            print("Dropped 1 fact: secret-like content")
            continue
        reviewed_facts.append(fact)
    if reviewed_facts:
        remember(user_id=user_id, facts=reviewed_facts)