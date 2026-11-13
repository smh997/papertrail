## Day 1 — 2026-10-15
- Scaffolded PaperTrail (FastAPI + Pydantic settings + AsyncAnthropic).
- Raw LLM call, no framework. Own the message list across turns.
- Gotchas: sync SDK call blocks the event loop → AsyncAnthropic; Anthropic takes `system` as a separate arg; 400 "credit too low" proved the whole path works before billing; the assistant-append is how the model remembers its OWN replies, not just mine.
## Day 2 — 2026-10-16
- Closed Week 1: concept check (context budget = hard 400, tokens ~4 chars, temp low for grounded) + solo gate.
- Rewrote chat() from memory — structure correct; fixed: anthropic (lowercase), AsyncAnthropic spelling, messages.create (plural).
## Day 3 — 2026-10-19
Week 2 RAG working end-to-end (432 chunks across 3 SOTA papers)
Ingestion:
- Hit Cohere trial limit: 100k tokens/MINUTE. Key insight: it's a *rate*, not a size cap — smaller batches don't help, you throttle over time. Fixed with retry+backoff.
- upsert (not add) makes re-runs idempotent.

Retrieval:
- cosine, search_query, top-k with scores — discriminates cleanly (~0.42 on-topic vs ~0.82 off-corpus).

Generation:
- Grounded + cited answers; refuses off-corpus (bread test passed) → real RAG, not a chatbot with search.
- Gotcha: Anthropic response.content is a list of typed blocks (thinking/text) — must filter to text blocks, not content[0].
## Day 4 — Week 3: first acting agent (tool-use loop)
- Built the Anthropic tool-use loop by hand (tools=, stop_reason fork, tool_use_id, feed tool_result back, iteration cap).
- First tool: search_arxiv (live arXiv API). Agent reformulated into 2 queries and filtered results on its own.
- Lesson: the MODEL decides whether to call a tool — "what is RAG?" it answered from memory; "find recent papers" it searched. Agent vs workflow, live.
## Day 5 — Week 3: agentic RAG (tool composition)
- Added ingest_paper tool (download arXiv PDF → reuse ingest.py pipeline). Refactored to import extract/chunk/embed/store — one source of truth.
- Agent now COMPOSES tools autonomously: search_arxiv → pick best id → ingest_paper, unprompted.
- Gotchas: installed arxiv lib has no download method (used urllib + pdf_url); Windows Python SSL CERTIFICATE_VERIFY_FAILED → fixed with certifi CA bundle, NOT by disabling verification.
## Day 6 — Week 3 complete: full agentic-RAG loop
- Added search_papers tool (wraps retrieve.py) → agent can ANSWER from the KB, not just add to it.
- Full loop proven on one prompt: search_arxiv → ingest_paper → search_papers → cited answer, model-chained.
- Grounding held inside the agent: it flagged when chunks didn't fully support a claim instead of over-claiming.
## Day 7 — Week 3 closed: agent shipped as a service
- /agent endpoint; agent() returns {answer, steps}. Tool-trace surfaced in the response (observability), not just stdout.
- Two live endpoints now: /ask (one-shot RAG) and /agent (multi-tool agentic RAG).
## Day 8 — Short-term memory, done right
- Statelessness → memory is text the orchestrator re-injects.
- Built fit_to_budget: sliding window by ESTIMATED TOKENS, not turn count
  (turn size varies 10→2000 tokens, so count is a bad proxy).
- Gotcha: store full, send trimmed view.
- Gotcha: reserve headroom for system + output, or you overflow on the response.
- Real lesson: budget is a COST decision — Haiku's 100K input-pricing cliff
  caps it far below the 1M window. Verified the spec instead of guessing.
- Watched trimming live: history 2→4→6 while view stayed capped. view=1 =
  model gets only the current turn = the lossy problem summarization fixes.
  ## Day 9 — Summarization (short-term memory, compress not drop)
- Hybrid: summary of old turns + recent turns verbatim.
- Anti-drift: never re-summarize the summary — raw turns through the model
  ONCE, then string-appended. Telephone game avoided.
- Summarization = an extra LLM call, fired on a token threshold (cost).
- Gotcha: keep-window must start with a user turn (Box-1 rule).
- Proved it: "Gold" from turn 1 survived into the summary and was recalled
  at turn 5 after the turn was drained. Step 1 would have forgotten it.
- Saw token-budget (not turn-count) confirm itself: tiny filler turns didn't
  trigger the drain for a while.
  ## Day 10 — Long-term memory = RAG over a per-user fact store
- remember = extract(LLM) → embed(search_document) → upsert w/ user_id metadata.
- recall  = embed query(search_query) → query w/ where={"user_id"} → top-k.
- Reused Week-2 machinery wholesale; only new thing is the user_id scope.
- Isolation is enforced IN the DB (where-filter), not app-side checks — and
  is only as safe as the user_id, which must come from auth, never user input.
- Proved cross-session: session B (empty short-term) recalled a fact from
  session A. Short-term memory structurally cannot do this.
- WEEK 5 COMPLETE: window → summarization → long-term store. Full memory box.
- Polished: async fact writes (BackgroundTasks, eventual consistency) + dedup on store (cosine threshold) — skips repeated facts.