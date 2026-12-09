"""Tests for the deterministic lexical retriever."""

import pytest

from rag.ingestion_pipeline import DocumentChunk
from rag.retriever import LexicalRetriever, tokenize


def make_chunk(chunk_id: str, text: str) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=chunk_id,
        source="test.md",
        text=text,
        start_char=0,
        end_char=len(text),
    )


@pytest.fixture()
def retriever() -> LexicalRetriever:
    chunks = [
        make_chunk("doc-0000", "Supplier risk assessment reviews financial stability and delivery."),
        make_chunk("doc-0001", "Safety stock protects critical materials against supply disruption."),
        make_chunk("doc-0002", "Compliance reporting documents regulatory exposure for each supplier."),
        make_chunk("doc-0003", "The weather today is sunny with a light breeze."),
    ]
    return LexicalRetriever(chunks)


def test_tokenize_lowercases_and_splits():
    assert tokenize("Supplier, Risk! 2024") == ["supplier", "risk", "2024"]


def test_search_returns_most_relevant_chunk_first(retriever):
    results = retriever.search("supplier risk assessment", top_k=3)

    assert results
    assert results[0].chunk.chunk_id == "doc-0000"
    assert results[0].score > 0.0


def test_search_finds_safety_stock_chunk(retriever):
    results = retriever.search("critical materials safety stock", top_k=1)

    assert len(results) == 1
    assert results[0].chunk.chunk_id == "doc-0001"


def test_unrelated_query_returns_nothing(retriever):
    results = retriever.search("airplane engine turbine", top_k=5)

    assert results == []


def test_top_k_limits_the_number_of_results(retriever):
    results = retriever.search("supplier", top_k=2)

    assert len(results) <= 2


def test_results_are_sorted_by_descending_score(retriever):
    results = retriever.search("supplier compliance", top_k=5)

    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)


def test_top_k_must_be_positive(retriever):
    with pytest.raises(ValueError, match="greater than zero"):
        retriever.search("supplier", top_k=0)
