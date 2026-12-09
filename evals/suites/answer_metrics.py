"""Measure answer quality: does the final answer text contain the expected fact?

Also reports the average answer length, because this metric rewards longer
answers: a longer snippet is more likely to contain the expected text while
being less useful to the buyer. Length is the cost of the score.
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
    lengths: list[int] = []
    by_kind: dict[str, list[bool]] = {}

    print("Answer evaluation (expected fact inside the final answer)")
    print("-" * 60)

    for case in cases:
        result = build_answer(case["question"], retriever)
        hit = case["expected_contains"].lower() in result.answer.lower()
        hits += hit
        lengths.append(len(result.answer))
        kind = case.get("kind", "direct")
        by_kind.setdefault(kind, []).append(hit)
        print(f"[{'HIT ' if hit else 'MISS'}] [{kind:7}] {case['question']}")

    print("-" * 60)
    print(f"Answer hit rate: {hits / len(cases):.2f} ({hits}/{len(cases)})")
    for kind, values in sorted(by_kind.items()):
        print(f"  {kind:7}: {sum(values) / len(values):.2f} ({sum(values)}/{len(values)})")
    print("-" * 60)
    print(f"Average answer length: {sum(lengths) / len(lengths):.0f} characters")
    print(f"Longest answer       : {max(lengths)} characters")


if __name__ == "__main__":
    main()