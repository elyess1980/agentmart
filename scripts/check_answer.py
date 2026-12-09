"""Demonstrate the full read-only flow without payment or LLM.

question -> retrieve -> cited extractive answer

This script does not charge any wallet. It only shows the answer contract.
"""

import json
from pathlib import Path

from rag.answerer import build_answer
from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever

CORPUS = Path("corpus")
QUESTION = "What measures help mitigate supply chain disruption?"


def main() -> None:
    chunks = ingest_directory(CORPUS)
    retriever = LexicalRetriever(chunks)
    result = build_answer(QUESTION, retriever)

    payload = {
        "question": QUESTION,
        "found": result.found,
        "mode": result.mode,
        "price_usdc": result.price_usdc,
        "retrieved_chunk_ids": result.retrieved_chunk_ids,
        "citations": [
            {"source": c.source, "chunk_id": c.chunk_id, "snippet": c.snippet}
            for c in result.citations
        ],
        "answer": result.answer,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
