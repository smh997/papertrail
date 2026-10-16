## Day 1 — 2026-10-15
- Scaffolded PaperTrail (FastAPI + Pydantic settings + AsyncAnthropic).
- Raw LLM call, no framework. Own the message list across turns.
- Gotchas: sync SDK call blocks the event loop → AsyncAnthropic; Anthropic takes `system` as a separate arg; 400 "credit too low" proved the whole path works before billing; the assistant-append is how the model remembers its OWN replies, not just mine.
## Day 2 — 2026-10-16
- Closed Week 1: concept check (context budget = hard 400, tokens ~4 chars, temp low for grounded) + solo gate.
- Rewrote chat() from memory — structure correct; fixed: anthropic (lowercase), AsyncAnthropic spelling, messages.create (plural).