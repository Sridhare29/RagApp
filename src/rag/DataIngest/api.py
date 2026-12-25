"""HTTP API for the React chat UI. Wraps pipeline.py.

Run from this folder:
  ..\..\..\.venv\Scripts\python.exe -m uvicorn api:app --port 8000
"""

import threading
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from pipeline import (
    active_llm,
    answer_with_sources,
    build_chain,
    build_vectorstore,
    load_documents,
)

# Filled in by a background thread so /api/health can report "loading"
# while the embedding model and index are being built.
state: dict = {"status": "loading", "error": None, "documents": 0}


def _build() -> None:
    try:
        docs = load_documents()
        state["vectorstore"] = build_vectorstore(docs)
        state["chain"] = build_chain()
        state["documents"] = len({d.metadata["source"] for d in docs})
        state["status"] = "ready"
    except Exception as exc:
        state["status"] = "error"
        state["error"] = str(exc)


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_dotenv()
    threading.Thread(target=_build, daemon=True).start()
    yield


app = FastAPI(title="RAG chat API", lifespan=lifespan)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/api/health")
def health() -> dict:
    provider, model = active_llm()
    return {
        "status": state["status"],
        "error": state["error"],
        "provider": provider,
        "model": model,
        "documents": state["documents"],
    }


# A plain def runs in FastAPI's thread pool, so a slow LLM call does not block the server.
@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    if state["status"] != "ready":
        raise HTTPException(503, "The documents are still being indexed. Try again shortly.")
    try:
        text, sources = answer_with_sources(
            req.question.strip(), state["vectorstore"], state["chain"]
        )
    except Exception as exc:
        raise HTTPException(502, str(exc)) from exc
    return {"answer": text, "sources": sources}
