"""FastAPI application factory for AgentMart.

Version 1 exposes:
- GET  /healthz
- POST /answer (API-key paywall)

Middlewares (outermost first):
- RequestIdMiddleware : adds X-Request-ID to every response
- RateLimitMiddleware : per-API-key, in-memory, 429 when exceeded
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from api.middleware.ratelimit import RateLimitMiddleware
from api.middleware.request_id import RequestIdMiddleware
from api.routes.answer import router as answer_router
from api.routes.wallet import router as wallet_router
from core.config import settings
from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever

CORPUS_PATH = Path("corpus")


@asynccontextmanager
async def lifespan(app: FastAPI):
    chunks = ingest_directory(CORPUS_PATH)
    app.state.retriever = LexicalRetriever(chunks)
    app.state.chunk_count = len(chunks)
    yield
    app.state.retriever = None


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestIdMiddleware)

    @app.get("/healthz")
    def healthz() -> dict:
        retriever = getattr(app.state, "retriever", None)
        return {
            "status": "ok",
            "app": settings.app_name,
            "environment": settings.environment,
            "payment_mode": settings.payment_mode,
            "chunks_loaded": getattr(app.state, "chunk_count", 0),
            "retriever_ready": retriever is not None,
        }

    app.include_router(answer_router)
    app.include_router(wallet_router)
    return app


app = create_app()

