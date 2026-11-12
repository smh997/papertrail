import tiktoken

from app.llm import chat

_ENCODER = tiktoken.get_encoding(encoding_name="cl100k_base")

def _estimate_tokens(message: dict) -> int:
    """Approximate token count for one message.
    cl100k_base is OpenAI's tokenizer, so this is an ESTIMATE for Claude —
    fine, because trimming only needs 'roughly how big', not an exact count."""
    return len(_ENCODER.encode(message["content"]))

def fit_to_budget(messages: list[dict], budget: int) -> list[dict]:
    """Keep the most recent whole turns whose cumulative token estimate fits
    budget. Oldest turns drop first. The system prompt is NOT in here —
    it lives in the system= arg, so it's never at risk."""
    keep = []
    total = 0
    for message in reversed(messages):
        cost = _estimate_tokens(message)
        if total + cost > budget:
            break
        keep.append(message)
        total += cost
    return list(reversed(keep))

def split_recent(recent: list[dict], keep_budget: int) -> tuple[list[dict], list[dict]]:
    """Split into (old, keep). keep = most recent turns under keep_budget tokens;
    old = everything before that (to be summarized). Same reverse-accumulate
    pattern as fit_to_budget — reused, not rewritten."""
    keep = []
    total = 0
    for message in reversed(recent):
        cost = _estimate_tokens(message)
        if total + cost > keep_budget:
            break
        keep.append(message)
        total += cost
    keep.reverse()
    old = recent[: len(recent) - len(keep)] 
    return old, keep

async def summarize(old_summary:str, turns:list[dict]) -> str:
    """Compress ONLY the new raw turns, then append to the old summary as text.
    The old summary is NEVER fed back through the model — only extended. Each
    raw turn passes through the summarizer exactly once. That's the anti-drift fix."""
    transcript = "\n".join(f"{m['role']}: {m['content']}" for m in turns)
    messages = [
        {"role": "system", "content": "You summarize conversations into terse factual notes."},
        {"role": "user", "content": "Summarize these turns into terse notes preserving durable facts, "
            f"decisions, names, and user preferences:\n\n{transcript}"}
    ]
    delta = (await chat(messages)).strip() 
    return f"{old_summary}\n{delta}".strip() if old_summary else delta