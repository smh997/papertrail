import arxiv
from anthropic import AsyncAnthropic
from app.config import settings
import asyncio
from app.utils import download_pdf
from app.ingest import extract_text, chunk_text, embed_documents, store_paper
from app.retrieve import retrieve

client = AsyncAnthropic(api_key=settings.anthropic_api_key)
_arxiv_client = arxiv.Client()

TOOLS = [
    {
        "name": "search_papers",
        "description": "Search the ingested knowledge base of papers for passages relevant to a query. Use this to ANSWER questions about papers already ingested. Returns labeled source chunks.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query."},
                "k": {"type": "integer", "description": "Number of top results to return."}
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_arxiv",
        "description": "Search arXiv for papers matching a query; returns titles, arXiv ids, and summaries.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search query."},
                "max_results": {"type": "integer", "description": "Maximum number of results to return."}
            },
            "required": ["query"]
        },
    },
    {
        "name": "ingest_paper",
        "description": "Download an arXiv paper by id and add it to the knowledge base for later search/answering.",
        "input_schema": {
            "type": "object",
            "properties": {
                "arxiv_id": {"type": "string", "description": "The arXiv id of the paper to ingest."}
            },
            "required": ["arxiv_id"]
        }
    }
]

def search_papers(query: str, k: int = 5):
    hits = retrieve(query, k)
    if not hits:
        return "No relevant chunks found in the knowledge base."
    return "\n\n".join([f"[{r['meta']['title']}#{r['meta']['chunk']}] {r['text']}" for r in hits])

def ingest_paper(arxiv_id: str) -> str:
    paper = next(_arxiv_client.results(arxiv.Search(id_list=[arxiv_id])))
    path = download_pdf(paper.pdf_url, arxiv_id)
    text = extract_text(path)
    chunks = chunk_text(text)
    embeddings = embed_documents(chunks)
    store_paper(arxiv_id, embeddings, chunks)
    return f"Ingested {arxiv_id}: {len(chunks)} chunks stored."


def search_arxiv(query: str, max_results: int = 5):
    search = arxiv.Search(query=query, max_results=max_results)
    results = []
    for result in _arxiv_client.results(search):
        results.append({
            "title": result.title,
            "arxiv_id": result.entry_id.split("/")[-1],
            "summary": result.summary[:300] + "..." if len(result.summary) > 300 else result.summary
        })
    return "".join(f"**{result['title']}** ({result['arxiv_id']})\n{result['summary']}\n\n" for result in results)

def run_tool(tool_name, input_data):
    if tool_name == "search_papers":
        query = input_data.get("query")
        k = input_data.get("k", 5)
        return search_papers(query, k)
    elif tool_name == "search_arxiv":
        query = input_data.get("query")
        max_results = input_data.get("max_results", 5)
        return search_arxiv(query, max_results)
    elif tool_name == "ingest_paper":
        arxiv_id = input_data.get("arxiv_id")
        return ingest_paper(arxiv_id)

async def agent(question):
    system_prompt = (
        "You are a research assistant with tools: search_arxiv (find papers), "
        "ingest_paper (add a paper to the knowledge base), and search_papers "
        "(retrieve passages from ingested papers). When answering questions about "
        "paper content, use search_papers and answer ONLY from the returned chunks, "
        "citing each claim with its [title#chunk] tag. If the chunks don't contain "
        "the answer, say so."
        )
    messages = [
        {"role": "user", "content": f"Question: {question}"}
    ]
    steps = []
    for _ in range(10):
        response = await client.messages.create(
            model=settings.model,
            max_tokens=1024,
            system=system_prompt,
            messages=messages,
            tools=TOOLS
        )
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            answer = "".join(block.text for block in response.content if block.type == "text")
            return {"answer": answer, "steps": steps}
        
        result = []
        for block in response.content:
            if block.type == "tool_use":
                # print(f"  [tool] {block.name}({block.input})")                                                                                                                                                                                                                                                                                            
                steps.append({"tool": block.name, "input": block.input})                                                                        
                tool_output = run_tool(block.name, block.input)
                result.append({"type": "tool_result", "tool_use_id": block.id, "content": tool_output})
        messages.append({"role": "user", "content": result})
    raise RuntimeError("Agent did not finish after 10 iterations.")


if __name__ == "__main__":
    question = "Find and ingest a recent paper on tool-use in agents, then tell me its main contribution."
    print(asyncio.run(agent(question))["answer"])