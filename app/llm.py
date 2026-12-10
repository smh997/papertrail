import asyncio
from app.config import settings
from app.budget import check_budget
from app.client import client

async def chat(messages: list[dict]) -> str:
    system = ""
    convo = []
    for m in messages:
        if m["role"] == "system":
            system = m["content"]
        else:
            convo.append(m)
    await check_budget(system, convo)
    response = await client.messages.create(
        model=settings.model,
        max_tokens=4096,
        system=system,
        messages=convo
    )
    return "".join(block.text for block in response.content if block.type == "text")

if __name__ == "__main__":
    msgs = [
        {"role": "system", "content": "You are a concise research assistant."},
        {"role": "user", "content": "In one sentence, what is retrieval-augmented generation?"},
    ]
    print(asyncio.run(chat(msgs)))