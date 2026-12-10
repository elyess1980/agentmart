"""Check the verifier against the real Groq API. Consumes a few requests."""

from llm.verifier import verify_answer

QUESTION = "What triggers an unplanned quality audit?"
GOOD = "An unplanned audit is triggered by a major customer complaint."
BAD = "An unplanned audit is triggered by a full moon."
SNIPPETS = ["An unplanned audit is triggered by a major customer complaint."]


def show(label: str, answer: str) -> None:
    verdict = verify_answer(QUESTION, answer, SNIPPETS)
    print(f"{label}: passed={verdict.passed} by_llm={verdict.checked_by_llm}")
    print(f"   model : {verdict.model}")
    print(f"   reason: {verdict.reason}")


def main() -> None:
    print("Verifier check against real Groq")
    print("-" * 40)
    show("GOOD answer", GOOD)
    show("BAD  answer", BAD)
    print("-" * 40)


if __name__ == "__main__":
    main()