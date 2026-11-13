import tiktoken, pypdf, cohere, chromadb, time
from app.config import settings
from pathlib import Path

def extract_text(pdf_path: str) -> str:
    reader = pypdf.PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"
    return text

enc = tiktoken.get_encoding("cl100k_base")

def chunk_text(text: str, size: int = 500, overlap: int = 50) -> list[str]:
    if size <= overlap:
        raise ValueError("size must be greater than overlap")
    tokens = enc.encode(text)
    chunks = []
    start = 0
    while start < len(tokens):
        window = tokens[start:start+size]
        chunks.append(enc.decode(window))
        start += size - overlap
    return chunks

co = cohere.ClientV2(api_key=settings.cohere_api_key)

def embed_documents(chunks: list[str]) -> list[list[float]]:
    output = []
    for i in range(0, len(chunks), 96):
        batch = chunks[i: i+96]
        for attempt in range(6):
            try:
                resp = co.embed(
                    texts = batch,
                    model = "embed-english-v3.0",
                    input_type = "search_document",
                    embedding_types = ["float"]
                )
                output.extend(resp.embeddings.float)
                break
            except cohere.errors.TooManyRequestsError:
                wait = 60
                print(f" rate limited - waiting {wait}s then retrying batch {i//96}")
                time.sleep(wait)
        else:
            raise RuntimeError("still rate limited after retries")
    return output


_CHROMA = Path(__file__).resolve().parent.parent / "chroma_db"
chroma_client = chromadb.PersistentClient(path=str(_CHROMA))
collection = chroma_client.get_or_create_collection(
    name="papers",
    metadata={"hnsw:space": "cosine"}
    )

def store_paper(paper_name: str, embeddings: list[list[float]], chunks: list[str]) -> None:
    collection.upsert(
        ids=[f"{paper_name}-{i}" for i in range(len(chunks))],
        embeddings=embeddings,
        documents=chunks,
        metadatas=[{"title": paper_name, "chunk": i} for i in range(len(chunks))]
    )


if __name__ == "__main__":
    papers_dir = Path(__file__).resolve().parent.parent / "papers"
    for pdf in sorted(papers_dir.glob("*.pdf")):
        name = pdf.stem
        text = extract_text(str(pdf))
        chunks = chunk_text(text)
        embeddings = embed_documents(chunks)
        store_paper(name, embeddings, chunks)
        print(f"{name}: {len(chunks)} chunks")


