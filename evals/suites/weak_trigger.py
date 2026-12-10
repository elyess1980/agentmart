"""Check whether the 'weak search' trigger catches the failing questions.

For each golden question we print the top BM25 score, the weak flag, and
whether the current answer contains the expected fact. No LLM is called.

What we want to learn:
- GOOD answers should mostly be NOT weak (the agent stays asleep, no quota);
- BAD answers should mostly be weak (the agent wakes up where it can help).
"""

import json
from pathlib import Path

from rag.answerer import build_answer
from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever
from tools.search_corpus import WEAK_SCORE_THRESHOLD, search_corpus

GOLDEN_PATH = Path("evals/datasets/golden_dataset.json")


def main() -> None:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8-sig"))
    retriever = LexicalRetriever(
        ingest_directory(Path(data.get("corpus_path", "corpus")))
    )

    good_weak = good_strong = bad_weak = bad_strong = 0
    bad_scores: list[float] = []
    good_scores: list[float] = []

    print(f"Weak-trigger check (threshold = {WEAK_SCORE_THRESHOLD})")
    print("-" * 74)

    for case in data["cases"]:
        search = search_corpus(retriever, case["question"])
        answer = build_answer(case["question"], retriever)
        is_good = case["expected_contains"].lower() in answer.answer.lower()

        if is_good:
            good_scores.append(search.top_score)
            good_weak += search.is_weak
            good_strong += not search.is_weak
        else:
            bad_scores.append(search.top_score)
            bad_weak += search.is_weak
            bad_strong += not search.is_weak

        label = "GOOD" if is_good else "BAD "
        flag = "WEAK  " if search.is_weak else "strong"
        print(f"[{label}] [{flag}] top={search.top_score:7.4f} | {case['question'][:46]}")

    print("-" * 74)
    print(f"GOOD answers: {good_strong} strong (agent asleep), {good_weak} weak (agent wakes, wasted quota)")
    print(f"BAD answers : {bad_weak} weak (agent can help), {bad_strong} strong (agent never tries)")
    if good_scores:
        print(f"GOOD top score: min {min(good_scores):.2f}, max {max(good_scores):.2f}")
    if bad_scores:
        print(f"BAD  top score: min {min(bad_scores):.2f}, max {max(bad_scores):.2f}")


if __name__ == "__main__":
    main()