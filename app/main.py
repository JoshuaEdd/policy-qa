import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictStr

from . import config
from .llm import LLMError
from .qa import PolicyQA

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")
state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["qa"] = PolicyQA()          # load policies and build the search index once, at startup
    yield


app = FastAPI(title="Company Policy Q&A Assistant", lifespan=lifespan)


class AskRequest(BaseModel):
    question: StrictStr               # must be a string; a number or a list is rejected


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message})


@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, exc: RequestValidationError):
    return error(422, "Body must be JSON with a 'question' string of 1-1000 characters")


@app.exception_handler(Exception)
async def unexpected(request: Request, exc: Exception):
    log.exception("Unexpected error")
    return error(500, "Internal error")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/ask")
async def ask(body: AskRequest):
    question = body.question
    if not question.strip():
        return error(422, "question must not be empty")
    if len(question) > 1000:
        return error(422, "question must be at most 1000 characters")
    try:
        result = await run_in_threadpool(state["qa"].ask, question)
    except LLMError as e:
        log.error("Model failure: %s", e)
        return error(500, f"Model provider unavailable: {e}")
    return result


def run():
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=config.PORT)