"""Tests for PDF reading and ingestion."""

from pathlib import Path

import pytest

from rag.ingestion_pipeline import ingest_directory, ingest_document, read_document
from tests.fakes import make_pdf


def test_pdf_text_is_extracted(tmp_path):
    path = make_pdf(
        tmp_path / "records.pdf",
        ["Supplier audit checklist.", "Keep shipping records for ten years."],
    )

    text = read_document(path)

    assert "shipping records" in text.lower()
    assert "supplier audit" in text.lower()


def test_pdf_is_chunked_with_source(tmp_path):
    path = make_pdf(tmp_path / "policy.pdf", ["A compliance policy with evidence."])

    chunks = ingest_document(path, chunk_size=200, chunk_overlap=20)

    assert len(chunks) == 1
    assert chunks[0].source.endswith("policy.pdf")
    assert chunks[0].chunk_id == "policy-0000"


def test_pdf_without_text_is_rejected(tmp_path):
    path = make_pdf(tmp_path / "scanned.pdf", [])

    with pytest.raises(ValueError, match="no extractable text"):
        read_document(path)


def test_corrupted_pdf_is_rejected(tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"this is not a pdf file")

    with pytest.raises(ValueError, match="Cannot read PDF"):
        read_document(path)


def test_ingest_directory_includes_pdf(tmp_path):
    (tmp_path / "notes.md").write_text("Markdown document.", encoding="utf-8")
    make_pdf(tmp_path / "report.pdf", ["PDF report about freight."])

    chunks = ingest_directory(tmp_path)

    assert {Path(c.source).suffix for c in chunks} == {".md", ".pdf"}