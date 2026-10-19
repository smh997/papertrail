import cohere, chromadb, time
from app.config import settings

co = cohere.ClientV2(api_key=settings.cohere_api_key)
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(name="papers")

def retrieve(query: str, k: int = 5):
    qvec = co.embed(
        texts=[query],
        model="embed-english-v3.0",
        input_type="search_query",
        embedding_types=["float"]
    ).embeddings.float[0]
    res = collection.query(query_embeddings=[qvec], n_results=k)
    return [
        {"id": i, "distance": d, "meta": m, "text": t} 
        for i, d, m, t in zip(res["ids"][0], res["distances"][0], res["metadatas"][0], res["documents"][0])]


if __name__ == "__main__":
    query = "how do I bake bread?"
    results = retrieve(query)
    print(f"Results for query: '{query}'")
    for r in results:
        print(f"ID: {r['id']}, Distance: {r['distance']}, Meta: {r['meta']}, Text: {r['text']}")