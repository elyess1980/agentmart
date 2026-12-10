"""Measure whether the LLM verifier blocks bad answers and spares good ones.

Ground truth comes from the golden dataset: an answer is GOOD when it
contains the expected fact. The verifier verdict is then compared to it.

Costs one Groq request per answered question (about 30).
"""

import json
from pathlib import Path

from llm.verifier import verify_answer
from rag.answerer import build_answer
from rag.ingestion_pipeline import ingest_directory
from rag.retriever import LexicalRetriever

GOLDEN_PATH = Path("evals/datasets/golden_dataset.json")
PRICE = 0.05


def main() -> None:
    data = json.loads(GOLDEN_PATH.read_text(encoding="utf-8-sig"))
    cases = data["cases"]
    retriever = LexicalRetriever(ingest_directory(Path(data.get("corpus_path", "corpus"))))

    good_pass = good_fail = bad_pass = bad_fail = 0
    not_found = 0
    llm_down = 0

    print("Verifier evaluation (ground truth vs LLM verdict)")
    print("-" * 70)

    for case in cases:
        result = build_answer(case["question"], retriever)

        if not result.found:
            not_found += 1
            print(f"[SKIP] no answer      | {case['question'][:52]}")
            continue

        is_good = case["expected_contains"].lower() in result.answer.lower()
        verdict = verify_answer(
            case["question"],
            result.answer,
            [c.snippet for c in result.citations],
        )

        if not verdict.checked_by_llm:
            llm_down += 1

        if is_good and verdict.passed:
            good_pass += 1
            label = "OK   billed   "
        elif is_good and not verdict.passed:
            good_fail += 1
            label = "LOST blocked  "
        elif not is_good and not verdict.passed:
            bad_fail += 1
            label = "SAVED blocked "
        else:
            bad_pass += 1
            label = "MISS billed   "

        print(f"[{label}] {case['question'][:52]}")
        if not verdict.passed:
            print(f"         reason: {verdict.reason[:90]}")

    answered = good_pass + good_fail + bad_pass + bad_fail
    billed = good_pass + bad_pass

    print("-" * 70)
    print(f"Questions answered     : {answered}  (skipped, no answer: {not_found})")
    print(f"LLM unavailable        : {llm_down}")
    print("-" * 70)
    print(f"Good answers billed    : {good_pass}")
    print(f"Good answers blocked   : {good_fail}   <- lost sales")
    print(f"Bad answers blocked    : {bad_fail}   <- the point of the verifier")
    print(f"Bad answers billed     : {bad_pass}   <- still wrong")
    print("-" * 70)

    if answered:
        before = answered * PRICE
        after = billed * PRICE
        wrong_before = (bad_pass + bad_fail) / answered
        wrong_after = (bad_pass / billed) if billed else 0.0
        print(f"Wrong among billed, before verifier: {wrong_before:.0%}")
        print(f"Wrong among billed, after verifier : {wrong_after:.0%}")
        print(f"Revenue on this set: {before:.2f} -> {after:.2f} USDC")


if __name__ == "__main__":
    main()