"""Tests for the read-only search_corpus tool."""

from pathlib import Path

from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever
from tools.search_corpus import WEAK_SCORE_THRESHOLD, search_corpus


def _retriever() -> LexicalRetriever:
    chunks = ingest_directory(Path("corpus"))
    return LexicalRetriever(chunks)


def test_strong_query_returns_hits_and_is_not_weak():
    result = search_corpus(_retriever(), "mitigate supply chain disruption")

    assert result.hits
    assert result.hits[0].score > 0
    assert result.is_weak is False
    assert result.top_score == result.hits[0].score


def test_hits_carry_source_and_chunk_id():
    result = search_corpus(_retriever(), "letter of credit")

    top = result.hits[0]
    assert top.chunk_id
    assert top.source.endswith((".md", ".pdf"))
    assert isinstance(top.text, str) and top.text


def test_empty_query_is_weak_and_returns_nothing():
    result = search_corpus(_retriever(), "   ")

    assert result.hits == []
    assert result.is_weak is True
    assert result.top_score == 0.0


def test_unrelated_query_is_weak():
    result = search_corpus(_retriever(), "airplane turbine engine repair manual")

    # Either no hit at all, or a top score below the weakness threshold.
    assert result.is_weak is True
    if result.hits:
        assert result.hits[0].score < WEAK_SCORE_THRESHOLD


def test_search_does_not_mutate_the_retriever():
    retriever = _retriever()
    before = len(retriever.search("supplier onboarding", top_k=5))

    search_corpus(retriever, "supplier onboarding")
    search_corpus(retriever, "another unrelated query")

    after = len(retriever.search("supplier onboarding", top_k=5))
    assert before == after