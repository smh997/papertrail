from dataclasses import dataclass
from pydantic import BaseModel, ConfigDict, Field
import arxiv
from app.config import settings
import asyncio
from app.outputguard import cite_key, fmt, CITATION_FIX, find_invalid_citations, redact_pii
from app.utils import download_pdf
from app.ingest import extract_text, chunk_text, embed_documents, store_paper
from app.retrieve import retrieve
from app.actions import add_pending
from app.spotlight import new_doc_id, spotlight, spotlight_rule
from app.client import client
from app.budget import BudgetExceeded, check_budget

_arxiv_client = arxiv.Client()

@dataclass
class ToolResult:
    text: str
    citations: set[str]

class SearchPapersArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=500, description="The search query.")
    k: int = Field(ge=1, le=20, default=5, description="Number of top results to return.")

class SearchArxivArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=500, description="The search query.")
    max_results: int = Field(ge=1, le=10, default=5, description="Maximum number of results to return.")

class IngestPaperArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    arxiv_id: str = Field(max_length=40, pattern=r"^[A-Za-z0-9./-]+$", description="The arXiv id of the paper to ingest.")

def search_papers(query: str, k: int = 5) -> ToolResult:
    hits = retrieve(query, k)
    if not hits:
        return ToolResult(text="No relevant chunks found in the knowledge base.", citations=set())
    return ToolResult(text="\n\n".join([fmt(r) for r in hits]), citations={cite_key(r) for r in hits})

def ingest_paper(arxiv_id: str) -> str:
    paper = next(_arxiv_client.results(arxiv.Search(id_list=[arxiv_id])), None)
    if paper is None:
        raise ValueError(f"arXiv id not found: {arxiv_id}")
    path = download_pdf(paper.pdf_url, arxiv_id)
    text = extract_text(path)
    chunks = chunk_text(text)
    embeddings = embed_documents(chunks)
    store_paper(arxiv_id, embeddings, chunks)
    return f"Ingested {arxiv_id}: {len(chunks)} chunks stored."


def search_arxiv(query: str, max_results: int = 5) -> str:
    search = arxiv.Search(query=query, max_results=max_results)
    results = []
    for result in _arxiv_client.results(search):
        results.append({
            "title": result.title,
            "arxiv_id": result.entry_id.split("/")[-1],
            "summary": result.summary[:300] + "..." if len(result.summary) > 300 else result.summary
        })
    return "".join(f"**{result['title']}** ({result['arxiv_id']})\n{result['summary']}\n\n" for result in results)

REGISTRY = {
    "search_papers": (SearchPapersArgs, search_papers, "Search the ingested knowledge base of papers for passages relevant to a query. Use this to ANSWER questions about papers already ingested. Returns labeled source chunks.", False),
    "search_arxiv": (SearchArxivArgs, search_arxiv, "Search arXiv for papers matching a query; returns titles, arXiv ids, and summaries.", False),
    "ingest_paper": (IngestPaperArgs, ingest_paper, "Request that an arXiv paper be downloaded by id and added to the knowledge base for later search/answering. Requires user approval; does not ingest immediately.", True)
}

TOOLS = [
    {"name": name, "description": desc, "input_schema": Args.model_json_schema()} for name, (Args, fn, desc, needs_approval) in REGISTRY.items()
]

def run_tool(tool_name, input_data, user_id, pending, retrieved):
    if tool_name not in REGISTRY:
        raise ValueError("Requested tool does not exist!")
    Args, fn, _, needs_approval = REGISTRY[tool_name]
    val_args = Args.model_validate(input_data, strict=True)
    clean_args = val_args.model_dump()
    if needs_approval:
        action_id = add_pending(user_id, tool_name, clean_args)
        pending.append({"id": action_id, "tool_name": tool_name, "args": clean_args})
        return f"Requested. Waiting for user approval (action {action_id}). Tell the user."
    out = fn(**clean_args)
    if isinstance(out, ToolResult):
        retrieved.update(out.citations)
        return out.text
    return out

def run_approved(tool_name, args):
    _, fn, _, _ = REGISTRY[tool_name]
    return fn(**args)

async def agent(question, user_id):
    doc_id = new_doc_id()
    system_prompt = (
        "You are a research assistant with tools: search_arxiv (find papers), "
        "ingest_paper (add a paper to the knowledge base), and search_papers "
        "(retrieve passages from ingested papers). When answering questions about "
        "paper content, use search_papers and answer ONLY from the returned chunks, "
        "citing each claim with its [title#chunk] tag. If the chunks don't contain "
        "the answer, say so."
        ) + "\n\n" + spotlight_rule(doc_id)
    messages = [
        {"role": "user", "content": f"Question: {question}"}
    ]
    steps = []
    pending = []
    retrieved = set()
    reasked = False
    for _ in range(10):
        try:
            await check_budget(system_prompt, messages, TOOLS)
        except BudgetExceeded as e:
            print(f"Token budget exceeded: {e.tokens} tokens.")
            return {"answer": "I reached my context limit before finishing. Here's what I did so far.", "steps": steps, "pending_actions": pending}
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
            invalid = find_invalid_citations(answer, retrieved)
            if invalid:
                print(f"Warning: Invalid citations found: {invalid}")
                if reasked:
                    return {"answer": "I couldn't produce an answer with verifiable citations.", "steps": steps, "pending_actions": pending}
                messages.append({"role": "user", "content": CITATION_FIX})
                reasked = True
                continue
            redacted_answer, found_pii = redact_pii(answer)
            if found_pii:
                print(f"Redacted PII: {found_pii}")
            return {"answer": redacted_answer, "steps": steps, "pending_actions": pending}
        result = []
        for block in response.content:
            if block.type == "tool_use":
                # print(f"  [tool] {block.name}({block.input})")                                                                                                                                                                                                                                                                                            
                steps.append({"tool": block.name, "input": block.input})     
                try:                                                                   
                    tool_output = run_tool(block.name, block.input, user_id, pending, retrieved)
                    result.append({"type": "tool_result", "tool_use_id": block.id, "content": spotlight(tool_output, doc_id)})
                except Exception as e:
                    print(block.name, e)
                    result.append({"type": "tool_result", "tool_use_id": block.id, "content": f"Error: {e}", "is_error": True})
        messages.append({"role": "user", "content": result})
    return {"answer": "Agent did not finish after 10 iterations.", "steps": steps, "pending_actions": pending}


if __name__ == "__main__":
    question = "Find and ingest a recent paper on tool-use in agents, then tell me its main contribution."
    print(asyncio.run(agent(question, "test"))["answer"])