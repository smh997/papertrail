from app.config import settings
from anthropic import omit
from app.client import client

class BudgetExceeded(Exception):
    """Raised when the budget has been exceeded."""
    def __init__(self, tokens: int):
        self.tokens = tokens
        super().__init__(f"Prompt is {tokens} tokens. It is over budget")

async def check_budget(system, messages, tools=omit) -> int:
    """Check if the total token count of the system prompt, messages, and tools exceeds the budget."""
    token_count_obj = await client.messages.count_tokens(model=settings.model, messages=messages, system=system, tools=tools)
    token_count = token_count_obj.input_tokens
    print(f"Token count: {token_count}, Budget: {settings.max_input_tokens}")
    if token_count > settings.max_input_tokens:
        raise BudgetExceeded(tokens=token_count)
    return token_count