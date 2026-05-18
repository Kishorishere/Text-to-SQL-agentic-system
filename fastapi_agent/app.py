import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from .agent import agent_process

app = FastAPI(
    title="Mini SQL Agent",
    description="Agentic Text-to-SQL system with Groq API + rule-based fallback",
    version="1.0",
)


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    question: str
    sql: str
    result: list | dict | None = None
    summary: str
    status: str
    timing_ms: int
    retries: int
    error: str | None = None


@app.get("/")
def root():
    return {"message": "Mini SQL Agent — POST /agent/sql with {'question': '...'}"}


@app.post("/agent/sql", response_model=QueryResponse)
def agent_sql(req: QueryRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="question is required")
    result = agent_process(req.question)
    return result
