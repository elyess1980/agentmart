"""FastAPI application factory for AgentMart.

Version 1 exposes a health check and the paid /answer endpoint.
The corpus is ingested once at startup and kept in memory.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from api.routes.answer import router as answer_router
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
    return app


app = create_app()
