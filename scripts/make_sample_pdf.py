"""Generate a small sample PDF inside the corpus.

The PDF is synthetic and exists so the corpus exercises the PDF reading
path, not only Markdown. Its content is a sample quality procedure.
"""

from pathlib import Path

from tests.fakes import make_pdf

TARGET = Path("corpus/samples/quality_audit.pdf")

LINES = [
    "Quality Audit Procedure (Sample)",
    "",
    "Scope",
    "A quality audit checks whether a supplier follows the agreed process.",
    "It covers incoming inspection, production control, and final release.",
    "",
    "Audit frequency",
    "Critical suppliers are audited once a year.",
    "Standard suppliers are audited every three years.",
    "An unplanned audit is triggered by a major customer complaint.",
    "",
    "Findings",
    "A major finding means the process failed and the product may be affected.",
    "A minor finding means the process was not followed but the product is safe.",
    "The supplier must send a corrective action plan within thirty days.",
    "",
    "Closure",
    "A finding is closed only after the auditor verifies the evidence.",
]


def main() -> None:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    make_pdf(TARGET, LINES)
    print(f"Created {TARGET} ({TARGET.stat().st_size} bytes)")


if __name__ == "__main__":
    main()