"""Tests for the extractive cited-answer generator."""

import pytest

from rag.answerer import build_answer
from rag.ingestion_pipeline import DocumentChunk
from rag.retriever import LexicalRetriever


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
    return LexicalRetriever(
        [
            make_chunk("risk-0000", "Supplier risk assessment reviews financial stability and delivery performance."),
            make_chunk("stock-0000", "Safety stock protects critical materials against supply disruption."),
            make_chunk("audit-0000", "Each audit record lists the responsible reviewer and the required actions."),
        ]
    )


def test_answer_has_citations_and_chunk_ids(retriever):
    result = build_answer("supplier financial stability", retriever, top_k=3)

    assert result.found is True
    assert result.mode == "extractive"
    assert result.citations
    assert result.citations[0].chunk_id == "risk-0000"
    assert "risk-0000" in result.retrieved_chunk_ids
    assert result.answer


def test_price_comes_from_argument_not_documents(retriever):
    result = build_answer("safety stock", retriever, top_k=3, price_usdc=0.07)

    assert result.price_usdc == 0.07


def test_unrelated_question_returns_no_answer(retriever):
    result = build_answer("airplane turbine maintenance", retriever, top_k=3)

    assert result.found is False
    assert result.citations == []
    assert result.retrieved_chunk_ids == []
    assert "No supporting information" in result.answer


def test_max_citations_is_respected(retriever):
    result = build_answer("supplier risk safety audit", retriever, top_k=3, max_citations=2)

    assert len(result.citations) <= 2


def test_empty_question_is_rejected(retriever):
    with pytest.raises(ValueError, match="empty"):
        build_answer("   ", retriever)


def test_snippet_is_trimmed(retriever):
    long_text = "word " * 200
    r = LexicalRetriever([make_chunk("long-0000", "supplier " + long_text)])
    result = build_answer("supplier", r, top_k=1)

    assert len(result.citations[0].snippet) <= 504


def test_snippet_is_the_relevant_sentence_not_the_chunk_start():
    text = (
        "# Title\n"
        "Companies face many challenges every year. "
        "Common mitigation measures include safety stock. "
        "The weather is sunny."
    )
    r = LexicalRetriever([make_chunk("doc-0000", text)])
    result = build_answer("mitigation measures", r, top_k=1)

    assert result.citations[0].snippet.startswith(
        "Common mitigation measures include safety stock."
    )
    assert "Companies face many challenges" not in result.citations[0].snippet
    assert "#" not in result.answer


def test_weak_results_are_dropped():
    r = LexicalRetriever(
        [
            make_chunk("strong-0000", "Supplier risk assessment covers supplier risk."),
            make_chunk("weak-0000", "The supplier pays invoices monthly."),
        ]
    )
    result = build_answer("supplier risk assessment", r, top_k=5)

    assert [c.chunk_id for c in result.citations] == ["strong-0000"]






def test_lost_api_key_answer_cites_runbook_and_gives_rotation_command(tmp_path):
    from pathlib import Path
    from shutil import copyfile

    from rag.answerer import build_answer
    from rag.ingestion_pipeline import ingest_directory
    from rag.retriever import LexicalRetriever

    runbook = Path(__file__).resolve().parents[2] / "docs" / "runbook.md"
    copyfile(runbook, tmp_path / "runbook.md")
    retriever = LexicalRetriever(ingest_directory(tmp_path))

    result = build_answer("I lost my API key. Which command replaces it?", retriever)

    assert result.found
    assert any(Path(c.source).name == "runbook.md" for c in result.citations)
    assert "uv run python -m scripts.rotate_test_key" in result.answer, result.answer
