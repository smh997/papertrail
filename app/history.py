import tiktoken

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