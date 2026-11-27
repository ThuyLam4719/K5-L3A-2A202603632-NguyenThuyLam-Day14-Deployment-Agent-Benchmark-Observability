"""Production-ready AI agent assembled for the Day 14 final project."""

import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import verify_api_key
from .config import settings
from .cost_guard import check_budget, record_cost
from .rate_limiter import check_rate_limit
from .redis_client import redis_healthy
from utils.mock_llm import ask as llm_ask


class JsonFormatter(logging.Formatter):
    """Format each application log record as one valid JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "lvl": record.levelname,
            "event": getattr(record, "agent_event", record.getMessage()),
        }
        for key in ("path", "method", "status", "ms", "environment"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


root_logger = logging.getLogger()
root_logger.handlers.clear()
_handler = logging.StreamHandler()
_handler.setFormatter(JsonFormatter())
root_logger.addHandler(_handler)
root_logger.setLevel(logging.INFO)
logger = logging.getLogger("agent")

_app_ready = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _app_ready
    _app_ready = True
    logger.info("startup", extra={"agent_event": "startup", "environment": settings.environment})
    try:
        yield
    finally:
        _app_ready = False
        logger.info("shutdown", extra={"agent_event": "shutdown"})


app = FastAPI(title="Production AI Agent", lifespan=lifespan)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    logger.info(
        "request",
        extra={
            "agent_event": "request",
            "path": request.url.path,
            "method": request.method,
            "status": response.status_code,
            "ms": elapsed_ms,
        },
    )
    return response


@app.get("/health")
def health():
    """Liveness probe; Redis failure must not make the process look dead."""
    return {"status": "ok", "environment": settings.environment}


@app.get("/ready")
def ready():
    """Readiness requires startup completion and a reachable Redis service."""
    if not _app_ready or not redis_healthy():
        raise HTTPException(status_code=503, detail="Agent is not ready")
    return {"ready": True}


@app.post("/ask")
def ask(body: AskRequest, api_key: str = Depends(verify_api_key)):
    """Authenticate, enforce limits, call the mock LLM, and record spend."""
    check_rate_limit(api_key)
    check_budget()
    answer = llm_ask(body.question)
    input_tokens = max(1, len(body.question.split()) * 2)
    output_tokens = max(1, len(answer.split()) * 2)
    record_cost(input_tokens, output_tokens)
    return {"question": body.question, "answer": answer}
