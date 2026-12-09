"""Measure retrieval quality with Recall@k on the golden dataset.

For each question we check whether the expected text appears inside any of
the top-k retrieved chunks. Recall@k is the fraction of questions where it does.
"""

import json
from pathlib import Path

from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever

GOLDEN_PATH = Path("evals/datasets/golden_dataset.json")
TOP_K = 5
PASS_THRESHOLD = 0.75


def main() -> None:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8-sig"))
    corpus_path = Path(data.get("corpus_path", "corpus"))
    cases = data["cases"]

    chunks = ingest_directory(corpus_path)
    retriever = LexicalRetriever(chunks)

    hits = 0
    print("Retrieval evaluation (Recall@%d)" % TOP_K)
    print("-" * 48)

    for case in cases:
        question = case["question"]
        needle = case["expected_contains"].lower()
        results = retriever.search(question, top_k=TOP_K)
        found = any(needle in r.chunk.text.lower() for r in results)
        hits += 1 if found else 0
        status = "HIT " if found else "MISS"
        print(f"[{status}] {question}")

    recall = hits / len(cases) if cases else 0.0
    print("-" * 48)
    print(f"Recall@{TOP_K}: {recall:.2f} ({hits}/{len(cases)})")

    if recall < PASS_THRESHOLD:
        raise SystemExit(
            f"Recall@{TOP_K}={recall:.2f} is below the {PASS_THRESHOLD:.2f} threshold."
        )

    print("Retrieval quality meets the threshold.")


if __name__ == "__main__":
    main()

