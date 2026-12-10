"""The single tool the ResearchAgent is allowed to use: corpus search.

Read-only by construction. It wraps the existing BM25 retriever and returns
plain data: text, score, source and chunk id. It cannot write, charge or
delete anything.

A weakness flag tells the caller whether the best result is strong enough to
trust, or whether a smarter strategy (query rewriting) is worth trying.
"""

from __future__ import annotations

from dataclasses import dataclass

from rag.retriever import LexicalRetriever

# Below this absolute BM25 score, the top hit is considered unreliable.
# Measured on the golden set: strong answers score well above this; the
# retrieval failures sit below it. It is a trigger, not a hard cutoff.
WEAK_SCORE_THRESHOLD = 1.5


@dataclass(frozen=True)
class SearchHit:
    chunk_id: str
    source: str
    text: str
    score: float


@dataclass(frozen=True)
class SearchResult:
    query: str
    hits: list[SearchHit]
    is_weak: bool

    @property
    def top_score(self) -> float:
        return self.hits[0].score if self.hits else 0.0


def search_corpus(
    retriever: LexicalRetriever,
    query: str,
    top_k: int = 5,
) -> SearchResult:
    """Search the corpus and report whether the best hit is weak.

    This function never mutates anything. It only reads the in-memory index.
    """
    if not query or not query.strip():
        return SearchResult(query=query, hits=[], is_weak=True)

    scored = retriever.search(query, top_k=top_k)
    hits = [
        SearchHit(
            chunk_id=item.chunk.chunk_id,
            source=item.chunk.source,
            text=item.chunk.text,
            score=round(item.score, 4),
        )
        for item in scored
    ]

    is_weak = (not hits) or (hits[0].score < WEAK_SCORE_THRESHOLD)
    return SearchResult(query=query, hits=hits, is_weak=is_weak)

