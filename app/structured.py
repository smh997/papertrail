from anthropic import AsyncAnthropic, omit
from app.config import settings
from pydantic import ValidationError

client = AsyncAnthropic(api_key=settings.anthropic_api_key)

async def ask_structured(Model, messages, system=None, max_tries=3, max_tokens=4096):
    messages = list(messages)
    for attempt in range(1, max_tries + 1):
        resp = await client.messages.create(
            model=settings.model,
            max_tokens=max_tokens,
            messages=messages,
            system=system if system else omit,
            output_config={"format": {"type": "json_schema", "schema": Model.model_json_schema()}}
        )
        raw = next((b.text for b in resp.content if b.type == "text"), "")
        print(f"attempt {attempt}: {raw}")
        if resp.stop_reason in ["refusal", "max_tokens"]:
            print("STOP:", resp.stop_reason,
          "| blocks:", [b.type for b in resp.content],
          "| output tokens:", resp.usage.output_tokens)
            return None
        try:
            return Model.model_validate_json(raw)
        except ValidationError as e:
            messages.append({"role": "assistant", "content": raw})
            messages.append({"role": "user", "content":
                f"Your output failed validation:\n{e}\nReturn corrected JSON only."})
    print("ask_structured FAILED after", max_tries, "tries:", Model.__name__)
    return None
