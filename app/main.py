from fastapi import FastAPI
from pydantic import BaseModel

from app.llm import chat
from app.generate import answer
from app.agent import agent

app = FastAPI(title="PaperTrail")

Sessions: dict[str, list[dict]] = {}

class ChatRequest(BaseModel):
    session_id: str
    message: str

class AskRequest(BaseModel):
    question: str
    k: int = 5

class AgentRequest(BaseModel):
    question: str


@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    if req.session_id not in Sessions:
        Sessions[req.session_id] = [{"role": "system", "content": "You are a concise research assistant"}]
    
    history = Sessions[req.session_id]
    history.append({"role": "user", "content": req.message})

    reply = await chat(history)

    history.append({"role": "assistant", "content": reply})

    return {"reply": reply}

@app.post("/ask")
async def ask_endpoint(req: AskRequest):
    response = await answer(req.question, req.k)
    return response

@app.post("/agent")
async def agent_endpoint(req: AgentRequest):
    return await agent(req.question)