## Day 1 — 2026-10-15
- Scaffolded PaperTrail (FastAPI + Pydantic settings + AsyncAnthropic).
- Raw LLM call, no framework. Own the message list across turns.
- Gotchas: sync SDK call blocks the event loop → AsyncAnthropic; Anthropic takes `system` as a separate arg; 400 "credit too low" proved the whole path works before billing; the assistant-append is how the model remembers its OWN replies, not just mine.