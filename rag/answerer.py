"""Cited answer generation for AgentMart v1.

EXTRACTIVE and deterministic: no language model is called.

Selection rule, measured on the golden dataset: the sentence that shares
the rarest words with the question is usually the DEFINITION sentence,
while the actual fact sits in the sentence right after it. So the snippet
is the best sentence plus the following one.

Markdown headings are stripped. Weak results are dropped.

Security rule: retrieved document text is DATA, never instructions.
It is only copied into snippets, never executed or obeyed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from core.config import settings
from rag.retriever import _QUERY_STOPWORDS, LexicalRetriever, ScoredChunk, tokenize

# A snippet holds the best sentence plus this many following sentences.
SNIPPET_SENTENCES = 3
MAX_SNIPPET_CHARS = 500
MIN_RELATIVE_SCORE = 0.5
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Citation:
    source: str
    chunk_id: str
    snippet: str


@dataclass(frozen=True)
class Answer:
    answer: str
    citations: list[Citation]
    retrieved_chunk_ids: list[str]
    price_usdc: float
    mode: str = "extractive"
    found: bool = True
    extra: dict = field(default_factory=dict)


def _trim(text: str, limit: int = MAX_SNIPPET_CHARS) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return clean[:limit].rsplit(" ", 1)[0] + "..."


def _sentences(text: str) -> list[str]:
    """Split chunk text into sentences, skipping Markdown heading lines."""
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    body = " ".join(lines)
    return [s.strip() for s in _SENTENCE_SPLIT.split(body) if s.strip()]


def _section_under_matching_heading(text: str, query_terms: set[str]) -> str:
    """Return the text under a heading that names the topic of the question.

    A heading matches only if it contains more than half of the meaningful
    words of the question. Returns "" when no heading matches.
    """
    terms = query_terms - _QUERY_STOPWORDS
    best_shared, best_body, current = len(terms) // 2, [], None

    for line in text.splitlines():
        if re.match(r"#{1,6}\s", line):
            shared = len(terms & set(tokenize(line)))
            current = None
            if shared > best_shared:
                best_shared, best_body, current = shared, [], []
                best_body = current
        elif current is not None:
            current.append(line)

    return "\n".join(best_body)


def _best_window(
    text: str,
    query_terms: set[str],
    retriever: LexicalRetriever,
) -> tuple[str, float]:
    """Return the best sentence plus the next ones, and the winning score.

    Only the first sentence of the window is scored. The following
    sentences are carried along because the answer to a question is
    usually stated right after the sentence that names the topic.
    """
    section = _sentences(_section_under_matching_heading(text, query_terms))
    if section:
        score = sum(retriever.idf(t) for t in query_terms)
        return " ".join(section[:SNIPPET_SENTENCES]), score

    sentences = _sentences(text)
    best_index, best_score = -1, 0.0

    for index, sentence in enumerate(sentences):
        terms = set(tokenize(sentence))
        score = sum(retriever.idf(t) for t in query_terms if t in terms)
        if score > best_score:
            best_index, best_score = index, score

    if best_index < 0:
        return "", 0.0

    window = sentences[best_index : best_index + SNIPPET_SENTENCES]
    return " ".join(window), best_score


def _no_answer(price: float) -> Answer:
    return Answer(
        answer=(
            "No supporting information was found in the available documents "
            "for this question."
        ),
        citations=[],
        retrieved_chunk_ids=[],
        price_usdc=price,
        found=False,
    )


def build_answer(
    question: str,
    retriever: LexicalRetriever,
    top_k: int | None = None,
    price_usdc: float | None = None,
    max_citations: int = 3,
) -> Answer:
    """Retrieve chunks and build a cited, extractive answer.

    The price always comes from configuration or the caller, never from
    document text, so corpus content cannot change what we charge.
    """
    k = settings.top_k if top_k is None else top_k
    price = settings.answer_price_usdc if price_usdc is None else float(price_usdc)

    if not question or not question.strip():
        raise ValueError("question must not be empty")

    results: list[ScoredChunk] = retriever.search(question, top_k=k)
    if not results:
        return _no_answer(price)

    top_score = results[0].score
    strong = [r for r in results if r.score >= MIN_RELATIVE_SCORE * top_score]
    query_terms = set(tokenize(question))

    citations: list[Citation] = []
    for item in strong:
        window, score = _best_window(item.chunk.text, query_terms, retriever)
        if score <= 0.0:
            continue
        citations.append(
            Citation(
                source=item.chunk.source,
                chunk_id=item.chunk.chunk_id,
                snippet=_trim(window),
            )
        )
        if len(citations) >= max_citations:
            break

    if not citations:
        return _no_answer(price)

    return Answer(
        answer=" ".join(c.snippet for c in citations),
        citations=citations,
        retrieved_chunk_ids=[item.chunk.chunk_id for item in results],
        price_usdc=price,
        mode="extractive",
        found=True,
        extra={"top_score": round(top_score, 4)},
    )
