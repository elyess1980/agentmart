"""Document ingestion utilities for AgentMart v1.

This version:
- reads UTF-8 Markdown and text files;
- reads text-based PDF files page by page (pypdf);
- normalizes unnecessary whitespace;
- splits documents into overlapping chunks;
- keeps source and chunk-position metadata.

PDF limits (by design, never silent):
- scanned PDFs (images only) have no text layer and are rejected;
- encrypted or corrupted PDFs are rejected with a clear error.
"""

from dataclasses import dataclass
from pathlib import Path
import re

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from core.config import settings

SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}


@dataclass(frozen=True)
class DocumentChunk:
    """One searchable section extracted from a source document."""

    chunk_id: str
    source: str
    text: str
    start_char: int
    end_char: int


def _read_pdf(path: Path) -> str:
    """Extract the text layer of a PDF, page by page."""
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise ValueError(f"Cannot read PDF (encrypted): {path}")
        pages = [(page.extract_text() or "") for page in reader.pages]
    except (PyPdfError, OSError) as exc:
        raise ValueError(f"Cannot read PDF (corrupted or invalid): {path}") from exc

    text = "\n\n".join(page.strip() for page in pages if page.strip())
    if not text:
        raise ValueError(
            f"PDF has no extractable text (probably scanned images): {path}"
        )
    return text


def read_document(path: Path) -> str:
    """Read one supported document and return its raw text."""
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported document type: {path.suffix}")

    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")

    if suffix == ".pdf":
        return _read_pdf(path)

    return path.read_text(encoding="utf-8-sig")


def normalize_text(text: str) -> str:
    """Normalize line endings and excessive spaces without removing paragraphs."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def chunk_text(
    text: str,
    source: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[DocumentChunk]:
    """Split normalized text into overlapping character-based chunks."""
    size = settings.chunk_size if chunk_size is None else chunk_size
    overlap = settings.chunk_overlap if chunk_overlap is None else chunk_overlap

    if size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0:
        raise ValueError("chunk_overlap cannot be negative")
    if overlap >= size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    clean_text = normalize_text(text)
    if not clean_text:
        return []

    chunks: list[DocumentChunk] = []
    start = 0
    index = 0

    while start < len(clean_text):
        target_end = min(start + size, len(clean_text))
        end = target_end

        if target_end < len(clean_text):
            paragraph_break = clean_text.rfind("\n\n", start, target_end)
            sentence_break = clean_text.rfind(". ", start, target_end)

            if paragraph_break > start:
                end = paragraph_break
            elif sentence_break > start:
                end = sentence_break + 1

            if end <= start:
                end = target_end

        chunk_content = clean_text[start:end].strip()

        if chunk_content:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{Path(source).stem}-{index:04d}",
                    source=source,
                    text=chunk_content,
                    start_char=start,
                    end_char=end,
                )
            )
            index += 1

        if end >= len(clean_text):
            break

        next_start = end - overlap
        if next_start <= start:
            next_start = end
        start = next_start

    return chunks


def ingest_document(
    path: Path,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[DocumentChunk]:
    """Read and split one document."""
    text = read_document(path)
    return chunk_text(
        text=text,
        source=path.as_posix(),
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def ingest_directory(path: Path) -> list[DocumentChunk]:
    """Ingest every supported document in a directory recursively."""
    if not path.is_dir():
        raise NotADirectoryError(f"Corpus directory not found: {path}")

    chunks: list[DocumentChunk] = []

    for document_path in sorted(path.rglob("*")):
        if document_path.is_file() and document_path.suffix.lower() in SUPPORTED_SUFFIXES:
            chunks.extend(ingest_document(document_path))

    return chunks