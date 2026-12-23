# PaperTrail

An agentic RAG research copilot over AI research papers, built from primitives: no LLM framework, every layer written by hand.

Ask questions about papers and get **grounded answers with citations** (or an honest "the sources don't say"). Let an **agent** search arXiv, request new papers for the knowledge base and search it. It **remembers** the conversation and lasting facts about you, and it's protected by **layered guardrails** that assume the model can be fooled.

> Learning project, built in public over a 16-week AI-engineering plan. Not deployed yet. See the [build log](LEARNING_LOG.md) for every bug, fix and measurement along the way.

---

## Features

| | What it does |
|---|---|
| **RAG with citations** | PDF → chunks → Cohere embeddings → Chroma. Answers cite `[title#chunk]` and refuse when the sources don't support an answer. |
| **Hand-written agent** | Tool-use loop over `search_arxiv`, `ingest_paper` and `search_papers`, with an iteration cap and the tool trace returned in the response. |
| **Memory** | Token-budgeted conversation window with summarization, plus long-term per-user facts (RAG over a fact store). |
| **Guardrails** | Auth and per-user scoping, validated tool calls, human approval for actions, prompt-injection containment, cost limits, citation checks, PII redaction. |

## Architecture

```mermaid
flowchart TD
    C["Client (X-API-Key)"] --> A["Auth: key → user_id<br/>everything scoped to that user"]
    A --> D["Request limits (422)"]
    D --> ASK["/ask: retrieve chunks"]
    D --> CHAT["/chat: history + summary + recalled facts"]
    D --> AG["/agent: tool loop"]
    ASK --> B["Token budget before each main Claude call (413; /agent returns partial work)"]
    CHAT --> B
    AG --> B
    B --> LLM["Claude: may be fooled by untrusted text"]
    LLM --> T["Tool gate: validated args,<br/>URL allowlist, approval queue"]
    T --> AG
    LLM --> O["Output checks: citations verified,<br/>PII redacted"]
    O --> R["Answer"]
```

Untrusted text (PDF chunks, tool results, recalled memory) is marked as data before it reaches the model. Actions the model proposes are queued until the user confirms them through an endpoint the model can't call.

## Stack

Python 3.12 (async) · FastAPI · Pydantic v2 + pydantic-settings · Anthropic SDK (Claude, tool use, structured outputs, token counting) · Cohere `embed-english-v3.0` · Chroma · pypdf · arxiv

## Quickstart

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

cp .env.example .env              # then put your real keys in .env (never commit it)
uvicorn app.main:app --reload
```

`.env` needs an Anthropic key, a Cohere key, the model name, and `API_KEYS`: a JSON map of client API key → user ID. See [`.env.example`](.env.example).

**Adding papers:** create a `papers/` folder in the repo root, put PDFs in it and run `python -m app.ingest`, or ask the agent to find and ingest an arXiv paper (it queues the ingest; you confirm it, see below).

## API

All requests need the `X-API-Key` header. Identity always comes from the key, never from the request body.

```bash
# One-shot RAG with citations
curl -X POST localhost:8000/ask -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"question": "What does the survey say about agentic RAG?", "k": 5}'

# Conversation with memory
curl -X POST localhost:8000/chat -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"session_id": "s1", "message": "I mostly read papers on retrieval."}'

# Agent with tools
curl -X POST localhost:8000/agent -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"question": "Find a recent paper on tool-use in agents and summarize it."}'

# Approve or reject an action the agent queued (IDs come back in "pending_actions")
curl -X POST localhost:8000/actions/<action_id>/confirm -H "X-API-Key: $KEY"
curl -X POST localhost:8000/actions/<action_id>/reject  -H "X-API-Key: $KEY"
```

## Security

The design rule: **the model can be fooled, so the code around it enforces the rules.** The system prompt, the user's message and every PDF chunk reach the model as one stream of text, so no prompt is a security boundary.

| Layer | What it does |
|---|---|
| **Identity** | API key → `user_id` on the server. Sessions, memory and pending actions are all keyed by user. Other users' objects return the same 404 as missing ones. |
| **Tools** | Pydantic argument models (`strict`, `extra="forbid"`, limits) generate the schema the model sees, so stated and enforced rules can't drift. The downloader allows only exact arXiv hosts over HTTPS, re-checks every redirect, caps size and time, and sanitises filenames. |
| **Human approval** | Ingesting a paper is queued, not run: one-time confirm, per-user cap of 5, reject endpoint, 15-minute expiry. |
| **Injection containment** | Untrusted text is wrapped in delimiters with a random per-request ID; fake markers are stripped. Memory facts are extracted only from the user's own words. |
| **Cost** | Request limits on every field; the whole prompt is token-counted before every answer, summary and agent call, against a budget that sits below the model's pricing cliff. |
| **Output** | Every cited `[title#chunk]` is checked against the chunks actually retrieved (from database metadata, never parsed from text). One re-ask, then fail closed. Emails, phone numbers and API-key patterns are redacted. |

**Red-team result:** with a simulated fully fooled model (attack calls sent straight to the code), **20/20 code-layer attacks were blocked.** A subtle injection hidden inside a paper chunk was obeyed **0/20** times, with and without spotlighting. That one is the model's own training, so it's a rate, not a guarantee.

**Known limits:**
- The citation check proves a source was retrieved, not that it supports the claim. A faithfulness eval is planned.
- The agent's tool set is chosen by endpoint, not per request on the server. A planner step is planned.
- The secret-fact filter is a blocklist and misses paraphrases.
- Sessions and the approval queue live in memory, and there is no per-user rate limit yet.

## Roadmap

- [x] Core LLM loop, RAG with citations, hand-written agent, short- and long-term memory
- [x] Guardrails and red-team
- [ ] Eval suite (faithfulness, relevance) and security tests in CI
- [ ] Tracing and a cost dashboard
- [ ] LangChain / LangGraph rebuild with a planner node
- [ ] Hybrid search and reranking, measured by evals
- [ ] Deployment on AWS (Docker, ECS Fargate, Secrets Manager)

## License

MIT, see [LICENSE](LICENSE).
