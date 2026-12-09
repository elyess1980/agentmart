"""Measure answer quality: does the final answer text contain the expected fact?

Retrieval can find the right chunk while the answer still shows the wrong
sentence. This metric checks the text the buyer actually pays for.
"""

import json
from pathlib import Path

from rag.answerer import build_answer
from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever

GOLDEN_PATH = Path("evals/datasets/golden_dataset.json")


def main() -> None:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8-sig"))
    cases = data["cases"]
    retriever = LexicalRetriever(ingest_directory(Path(data.get("corpus_path", "corpus"))))

    hits = 0
    by_kind: dict[str, list[bool]] = {}
    print("Answer evaluation (expected fact inside the final answer)")
    print("-" * 60)

    for case in cases:
        result = build_answer(case["question"], retriever)
        hit = case["expected_contains"].lower() in result.answer.lower()
        hits += hit
        kind = case.get("kind", "direct")
        by_kind.setdefault(kind, []).append(hit)
        print(f"[{'HIT ' if hit else 'MISS'}] [{kind:7}] {case['question']}")

    print("-" * 60)
    print(f"Answer hit rate: {hits / len(cases):.2f} ({hits}/{len(cases)})")
    for kind, values in sorted(by_kind.items()):
        print(f"  {kind:7}: {sum(values) / len(values):.2f} ({sum(values)}/{len(values)})")


if __name__ == "__main__":
    main()
