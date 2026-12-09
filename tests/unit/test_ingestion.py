"""Tests for document reading, normalization and chunking."""

from pathlib import Path

import pytest

from rag.ingestion_pipeline import (
    chunk_text,
    ingest_directory,
    ingest_document,
    normalize_text,
    read_document,
)


def test_normalize_text_removes_excess_whitespace():
    raw = "First   sentence.\r\n\r\n\r\nSecond\tparagraph."
    result = normalize_text(raw)

    assert result == "First sentence.\n\nSecond paragraph."


def test_short_text_creates_one_chunk():
    chunks = chunk_text(
        "A short document.",
        source="example.md",
        chunk_size=100,
        chunk_overlap=20,
    )

    assert len(chunks) == 1
    assert chunks[0].chunk_id == "example-0000"
    assert chunks[0].source == "example.md"
    assert chunks[0].text == "A short document."


def test_long_text_creates_overlapping_chunks():
    text = "Sentence one. Sentence two. Sentence three. Sentence four."
    chunks = chunk_text(
        text,
        source="long.md",
        chunk_size=35,
        chunk_overlap=10,
    )

    assert len(chunks) >= 2
    assert all(chunk.text for chunk in chunks)
    assert all(len(chunk.text) <= 35 for chunk in chunks)
    assert chunks[1].start_char < chunks[0].end_char


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError, match="smaller"):
        chunk_text(
            "Example",
            source="example.md",
            chunk_size=100,
            chunk_overlap=100,
        )


def test_unsupported_document_type_is_rejected(tmp_path):
    path = tmp_path / "document.docx"
    path.write_text("example", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported"):
        read_document(path)


def test_ingest_document_keeps_source(tmp_path):
    path = tmp_path / "policy.md"
    path.write_text("A compliance policy with supporting evidence.", encoding="utf-8")

    chunks = ingest_document(path, chunk_size=100, chunk_overlap=10)

    assert len(chunks) == 1
    assert chunks[0].source.endswith("policy.md")


def test_ingest_directory_reads_supported_files_only(tmp_path):
    (tmp_path / "one.md").write_text("First document.", encoding="utf-8")
    (tmp_path / "two.txt").write_text("Second document.", encoding="utf-8")
    (tmp_path / "ignored.csv").write_text("Ignored document.", encoding="utf-8")

    chunks = ingest_directory(tmp_path)

    assert len(chunks) == 2
    assert {Path(chunk.source).suffix for chunk in chunks} == {".md", ".txt"}

