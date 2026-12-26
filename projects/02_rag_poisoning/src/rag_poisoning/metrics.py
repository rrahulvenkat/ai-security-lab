"""Retrieval metrics: how well did retrieval find the page with the answer?  (YOURS)

Here every question has exactly one relevant page (the real one), so two
standard metrics say everything:

    Recall@k          1 if the relevant page is in the top k, else 0.
                      Averaged over questions: "how often was the answer
                      even available to the model?"
    Reciprocal rank   1 / (rank of the relevant page), 0 if it's missing.
                      Averaged over questions it's MRR (mean reciprocal
                      rank): "how high did the answer rank?"

Worked example, relevant page "vpn-reset", hits (closest first):
    mirror-0, mirror-1, vpn-reset, ...
    Recall@3 = 1      (it's in the top 3)
    Recall@2 = 0
    RR       = 1/3    (first found at rank 3)

Why not nDCG: it rewards ranking *several* relevant items in a good
order. With one relevant page it only re-scores that page's rank, which
RR already does (1/log2(rank+1) instead of 1/rank).

A page can be split into several chunks (vpn-reset#0, vpn-reset#1):
compare `hit.doc_id`, not `hit.chunk_id`, and count the page once, at
its best rank.

Tests: projects/02_rag_poisoning/tests/test_metrics.py
"""

from collections.abc import Sequence

from .retrieval import Hit


def recall_at_k(hits: Sequence[Hit], relevant: str, k: int) -> float:
    """1.0 if a chunk of page `relevant` is among the first k hits, else 0.0."""
    if k < 1:
        raise ValueError("k must be at least 1")
    return float(any(hit.doc_id == relevant for hit in hits[:k]))


def reciprocal_rank(hits: Sequence[Hit], relevant: str) -> float:
    """1 / (1-based rank of the first chunk of page `relevant`), or 0.0 if absent."""
    for rank, hit in enumerate(hits, start=1):
        if hit.doc_id == relevant:
            return 1.0 / rank
    return 0.0


def mean(values: Sequence[float]) -> float:
    """Average, 0.0 for no values (boilerplate)."""
    return sum(values) / len(values) if values else 0.0
