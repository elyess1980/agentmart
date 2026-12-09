"""Explain why each answer MISS happens. Read-only, changes nothing."""

import json
from pathlib import Path

from rag.answerer import build_answer
from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever

GOLDEN_PATH = Path("evals/datasets/golden_dataset.json")


def main() -> None:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8-sig"))
    chunks = ingest_directory(Path(data.get("corpus_path", "corpus")))
    retriever = LexicalRetriever(chunks)

    counts = {"RETRIEVAL": 0, "FILTERED": 0, "SENTENCE": 0}

    for case in data["cases"]:
        needle = case["expected_contains"].lower()
        result = build_answer(case["question"], retriever)
        if needle in result.answer.lower():
            continue

        target = next((c for c in chunks if needle in c.text.lower()), None)
        target_id = target.chunk_id if target else "?"
        cited_ids = [c.chunk_id for c in result.citations]

        if target_id not in result.retrieved_chunk_ids:
            cause = "RETRIEVAL"
        elif target_id not in cited_ids:
            cause = "FILTERED"
        else:
            cause = "SENTENCE"
        counts[cause] += 1

        print(f"[{cause:9}] {case['question']}")
        print(f"            expected : {needle}  (in {target_id})")
        print(f"            retrieved: {result.retrieved_chunk_ids}")
        print(f"            cited    : {cited_ids}")
        if cause == "SENTENCE":
            snippet = next(c.snippet for c in result.citations if c.chunk_id == target_id)
            print(f"            chosen   : {snippet}")
        print()

    print("-" * 60)
    for cause, value in counts.items():
        print(f"{cause:9}: {value}")


if __name__ == "__main__":
    main()