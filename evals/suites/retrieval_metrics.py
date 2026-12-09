"""Measure retrieval quality on the golden dataset.

Reports Recall@1, Recall@3, Recall@5 and MRR, overall and by question kind.
The decision thresholds use Recall@3 because the corpus is still small.
This script reports a verdict but does not fail: it is a measurement step.
"""

import json
from pathlib import Path

from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever

GOLDEN_PATH = Path("evals/datasets/golden_dataset.json")
KS = (1, 3, 5)
DECISION_K = 3


def recall_at(ranks: list[int | None], k: int) -> float:
    if not ranks:
        return 0.0
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def main() -> None:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8-sig"))
    cases = data["cases"]

    chunks = ingest_directory(Path(data.get("corpus_path", "corpus")))
    retriever = LexicalRetriever(chunks)

    print(f"Corpus: {len({c.source for c in chunks})} documents, {len(chunks)} chunks")
    print("-" * 60)

    ranks: list[int | None] = []
    kinds: list[str] = []

    for case in cases:
        needle = case["expected_contains"].lower()
        results = retriever.search(case["question"], top_k=max(KS))
        rank = None
        for position, item in enumerate(results, start=1):
            if needle in item.chunk.text.lower():
                rank = position
                break
        ranks.append(rank)
        kinds.append(case.get("kind", "direct"))
        label = f"rank {rank}" if rank else "MISS  "
        print(f"[{label}] [{kinds[-1]:7}] {case['question']}")

    print("-" * 60)
    for k in KS:
        print(f"Recall@{k}: {recall_at(ranks, k):.2f}")
    mrr = sum((1 / r) if r else 0.0 for r in ranks) / len(ranks)
    print(f"MRR     : {mrr:.2f}")

    print("-" * 60)
    for kind in sorted(set(kinds)):
        subset = [r for r, k in zip(ranks, kinds) if k == kind]
        print(f"Recall@{DECISION_K} for {kind:7}: {recall_at(subset, DECISION_K):.2f} ({len(subset)} questions)")

    decision = recall_at(ranks, DECISION_K)
    print("-" * 60)
    if decision >= 0.85:
        print(f"Verdict: Recall@{DECISION_K}={decision:.2f}. Keep BM25 for v1.")
    elif decision >= 0.75:
        print(f"Verdict: Recall@{DECISION_K}={decision:.2f}. Test a hybrid (BM25 + embeddings).")
    else:
        print(f"Verdict: Recall@{DECISION_K}={decision:.2f}. Move to local semantic embeddings.")


if __name__ == "__main__":
    main()
