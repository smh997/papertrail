from fastapi import Depends, FastAPI
from pydantic import BaseModel

from app.llm import chat
from app.generate import answer
from app.agent import agent
from app.config import settings
from app.history import split_recent, summarize
from app.memory import  recall, store_facts
from fastapi import BackgroundTasks
from app.auth import get_user_id
from typing import Annotated

app = FastAPI(title="PaperTrail")

Sessions: dict[tuple[str, str], dict] = {}

SYSTEM_PROMPT = "You are a concise research assistant"

class ChatRequest(BaseModel):
    session_id: str
    message: str

class AskRequest(BaseModel):
    question: str
    k: int = 5

class AgentRequest(BaseModel):
    question: str


@app.post("/chat")
async def chat_endpoint(req: ChatRequest, background_tasks: BackgroundTasks, user_id: Annotated[str, Depends(get_user_id)]):
    state = Sessions.setdefault((user_id, req.session_id), {"summary": "", "recent": []})
    state["recent"].append({"role": "user", "content": req.message})

    old, keep = split_recent(state["recent"], settings.recent_budget)

    while keep and keep[0]["role"] == "assistant":
        old.append(keep.pop(0))

    if old:
        state["summary"] = await summarize(state["summary"], old)
        state["recent"] = keep

    facts = recall(user_id=user_id, query=req.message, k=3)
    
    system = SYSTEM_PROMPT
    if facts:
        system += f"\n\nKnown facts about the user:\n" + "\n".join(f"- {f}" for f in facts)
    if state["summary"]:
        system += f"\n\nSummary of previous conversation:\n{state['summary']}"

    messages = [{"role": "system", "content": system}] + state["recent"]
    
    reply = await chat(messages)

    state["recent"].append({"role": "assistant", "content": reply})

    background_tasks.add_task(store_facts, user_id=user_id, user_msg=req.message, reply=reply)

    return {"reply": reply}

@app.post("/ask")
async def ask_endpoint(req: AskRequest, user_id: Annotated[str, Depends(get_user_id)]):
    response = await answer(req.question, req.k)
    return response

@app.post("/agent")
async def agent_endpoint(req: AgentRequest, user_id: Annotated[str, Depends(get_user_id)]):
    return await agent(req.question)