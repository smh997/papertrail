from fastapi import FastAPI
from pydantic import BaseModel

from app.config import settings
from app.llm import chat

app = FastAPI(title="PaperTrail")

Sessions: dict[str, list[dict]] = {}

SYSTEM_PROMPT = "You are a concise research assistant"

class ChatRequest(BaseModel):
    session_id: str
    message: str


@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    if req.session_id not in Sessions:
        Sessions[req.session_id] = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    history = Sessions[req.session_id]
    history.append({"role": "user", "content": req.message})

    reply = await chat(history)

    history.append({"role": "assistant", "content": reply})

    return {"reply": reply}