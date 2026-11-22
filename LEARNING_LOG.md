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
## Day 11 — 2026-11-16 — Week 6 L1: guardrails threat model
- Root cause of prompt injection: system prompt, user msg and PDF text are ONE token
  stream. The model can't tell instructions from data, so a prompt can't be the boundary.
- Direct (user types it) vs indirect (hidden in data the system reads). PaperTrail's real
  risk is indirect: anyone can upload a paper to arXiv.
- Lethal trifecta (Willison): private data + untrusted content + a way to send data out.
  PaperTrail had all 3: recall() facts + PDF chunks + download_pdf(url the model picks).
- "Catches 95% of attacks" is a failing grade: attackers retry. Probabilistic guards are
  one layer; deterministic code is the floor.
- Defense order: architecture > code rules (auth, allowlists, schemas) > guessing layers
  (spotlighting, classifiers).
## Day 12 — 2026-11-17 — Week 6 L2: identity, not trust
- Hole: user_id came from the request body. Anyone could send "alice" and read her facts.
  The Chroma where-filter was correct, but a filter is only as safe as its input.
- Fix: API key in X-API-Key header → server maps key → user_id (FastAPI Depends +
  APIKeyHeader(auto_error=False), raise 401 ourselves). Client never sends user_id.
- secrets.compare_digest on .encode()'d bytes: constant-time compare, no crash on odd chars.
- Second hole, same bug: Sessions keyed by client-chosen session_id. Fix: key by
  (user_id, session_id). AuthN = who you are; AuthZ = what you can touch. Need both.
- Tested with a deterministic print, not model replies: Bob + Alice's session_id → empty session.
- Side finding: extract_facts skipped "secret word" by luck, not by rule. Dedup missed a
  rephrased duplicate (inconsistent fact format) → fix in L4.
## Day 13 — 2026-11-19 — Week 6 L3: locking download_pdf
- URL allowlist on PARSED parts (urlsplit): scheme https, hostname in an exact set, no
  port, no username. Plain-text "arxiv in url" lets arxiv.org.evil.com,
  evil.com/arxiv.org and arxiv.org@evil.com through.
- The allowlist protects the destination, not the content: secrets in ?query sent to
  arXiv are harmless because arXiv isn't the attacker.
- Redirects: urllib follows them silently → custom HTTPRedirectHandler re-checks every hop.
- Size cap: read(MAX+1), check length, only then open the file. Timeout=30.
- Path traversal: arxiv_id is model-chosen → "..\..\x" escapes papers/. Regex allowlist
  after replace("/").
- Raise low, catch high: download_pdf only raises; the caller decides what to do.
## Day 14 — 2026-11-20 — Week 6 L3: tool-call guardrails
- No try/except in the loop meant one bad tool call crashed /agent with a 500.
  Now: catch → log → tool_result with is_error: True and a short message (no traceback).
- Model-chosen numbers need limits: max_results=5000 = token bomb (OWASP LLM10).
- Gotcha I kept hitting: inverted conditions. Read each guard out loud: "if query IS a
  string → error" sounds wrong.
- Gotcha: try/except can HIDE bugs. An unbound-variable error became "Error: …" to the
  model and the agent quietly couldn't search. The log line is the only witness.
- next(iter) on empty → StopIteration with an EMPTY message. Use next(iter, None) +
  a clear ValueError.
## Day 15 — 2026-11-21 — Week 6 L3: tool registry refactor
- Rules lived in 2 places (TOOLS schema vs ifs in run_tool) → drift. Now each tool =
  Pydantic Args model + plain fn + description in a REGISTRY. TOOLS is generated with
  model_json_schema(). run_tool is 5 lines and never changes.
- strict=True: no silent "5"→5 or True→1. The model's mistakes get reported, not fixed.
- Pydantic gotchas: ge/le are for numbers (strings use min_length/max_length);
  model_dump() needs the (); in [a-z.-/] a dash in the middle is a RANGE (put - last).
- Baseline tests before refactoring → same OK/ERROR pattern after. Tests make refactors safe.
- Real agent run proved Claude accepts the generated schemas.
- Found: same paper cited as 2607.04686 and 2607.04686v1 → duplicates in KB. Logged for Week 7.
- Agent ingested a paper WITHOUT asking → that's next (human-in-the-loop).