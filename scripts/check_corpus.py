"""Inspect the local corpus without displaying full document contents."""

from pathlib import Path

from rag.ingestion_pipeline import ingest_directory

CORPUS_PATH = Path("corpus")


def main() -> None:
    chunks = ingest_directory(CORPUS_PATH)

    sources = sorted({chunk.source for chunk in chunks})
    total_characters = sum(len(chunk.text) for chunk in chunks)

    print("AgentMart corpus check")
    print("-" * 32)
    print(f"documents : {len(sources)}")
    print(f"chunks    : {len(chunks)}")
    print(f"characters: {total_characters}")

    for source in sources:
        source_chunks = [chunk for chunk in chunks if chunk.source == source]
        print(f"- {source}: {len(source_chunks)} chunk(s)")

    print("-" * 32)

    if not chunks:
        raise SystemExit("Corpus contains no supported documents.")

    print("Corpus ingestion completed successfully.")


if __name__ == "__main__":
    main()
