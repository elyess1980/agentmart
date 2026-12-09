"""Deterministic lexical retriever for AgentMart v1.

No external model and no native extension. This is a BM25-style keyword
retriever that scores each chunk against the query. It is deterministic:
the same query and corpus always return the same ranking.

Semantic embeddings (step 10C) will be added only if Recall@k on the
golden dataset shows this baseline is not good enough.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from rag.ingestion_pipeline import DocumentChunk

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Common query words carry almost no subject meaning. Ignoring them prevents
# unrelated questions from matching a document only through words such as
# "an", "the", "how", or "what".
_QUERY_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "of", "on", "or",
    "the", "to", "was", "were", "what", "when", "where", "which",
    "who", "why", "with",
}

# BM25 tuning constants. k1 controls term-frequency saturation, b controls
# how strongly document length is penalized. These are standard defaults.
_K1 = 1.5
_B = 0.75


def tokenize(text: str) -> list[str]:
    """Lowercase the text and keep alphanumeric tokens only."""
    return _TOKEN_RE.findall(text.lower())


@dataclass(frozen=True)
class ScoredChunk:
    """A chunk together with its relevance score for one query."""

    chunk: DocumentChunk
    score: float


class LexicalRetriever:
    """In-memory BM25 retriever over a list of document chunks."""

    def __init__(self, chunks: list[DocumentChunk]) -> None:
        self._chunks = list(chunks)
        self._doc_tokens: list[list[str]] = [tokenize(c.text) for c in self._chunks]
        self._doc_len: list[int] = [len(tokens) for tokens in self._doc_tokens]

        total_len = sum(self._doc_len)
        count = len(self._doc_tokens)
        self._avg_len: float = (total_len / count) if count else 0.0

        # Document frequency: how many chunks contain each term at least once.
        self._doc_freq: Counter[str] = Counter()
        for tokens in self._doc_tokens:
            for term in set(tokens):
                self._doc_freq[term] += 1

        self._n_docs: int = count

    def _idf(self, term: str) -> float:
        """Inverse document frequency with the BM25 smoothing form."""
        df = self._doc_freq.get(term, 0)
        return math.log(1 + (self._n_docs - df + 0.5) / (df + 0.5))

    def idf(self, term: str) -> float:
        """Public access to a term weight, used to pick the best sentence."""
        return self._idf(term)

    def _score_doc(self, query_terms: list[str], doc_index: int) -> float:
        tokens = self._doc_tokens[doc_index]
        if not tokens:
            return 0.0

        counts = Counter(tokens)
        length = self._doc_len[doc_index]
        score = 0.0

        for term in query_terms:
            tf = counts.get(term, 0)
            if tf == 0:
                continue
            idf = self._idf(term)
            denom = tf + _K1 * (1 - _B + _B * (length / (self._avg_len or 1)))
            score += idf * (tf * (_K1 + 1)) / denom

        return score

    def search(self, query: str, top_k: int = 5) -> list[ScoredChunk]:
        """Return the top_k chunks for a query, highest score first.

        Chunks with a score of zero (no shared term) are never returned.
        Ties are broken by chunk_id so results stay deterministic.
        """
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        query_terms = [term for term in tokenize(query) if term not in _QUERY_STOPWORDS]
        if not query_terms or not self._chunks:
            return []

        scored = [
            ScoredChunk(chunk=self._chunks[i], score=self._score_doc(query_terms, i))
            for i in range(len(self._chunks))
        ]
        scored = [s for s in scored if s.score > 0.0]
        scored.sort(key=lambda s: (-s.score, s.chunk.chunk_id))
        return scored[:top_k]



