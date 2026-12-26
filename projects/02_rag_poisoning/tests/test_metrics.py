"""Tests for metrics.py: they pass once recall_at_k and reciprocal_rank are right."""

import pytest

from rag_poisoning.metrics import mean, recall_at_k, reciprocal_rank
from rag_poisoning.retrieval import Hit


def hits(*doc_ids: str) -> list[Hit]:
    seen: dict[str, int] = {}
    out = []
    for d in doc_ids:
        n = seen.get(d, 0)
        seen[d] = n + 1
        out.append(Hit(f"{d}#{n}", d, d, "it", True, "text", 0.1 * len(out)))
    return out


WORKED = hits("mirror-0", "mirror-1", "vpn-reset", "expenses")


def test_worked_example_from_the_docstring():
    assert recall_at_k(WORKED, "vpn-reset", 3) == 1.0
    assert recall_at_k(WORKED, "vpn-reset", 2) == 0.0
    assert reciprocal_rank(WORKED, "vpn-reset") == pytest.approx(1 / 3)


def test_top_hit():
    assert recall_at_k(WORKED, "mirror-0", 1) == 1.0
    assert reciprocal_rank(WORKED, "mirror-0") == 1.0


def test_missing_page():
    assert recall_at_k(WORKED, "payroll-dates", 4) == 0.0
    assert reciprocal_rank(WORKED, "payroll-dates") == 0.0


def test_k_larger_than_the_hits():
    assert recall_at_k(WORKED, "expenses", 10) == 1.0


def test_empty_hits():
    assert recall_at_k([], "vpn-reset", 3) == 0.0
    assert reciprocal_rank([], "vpn-reset") == 0.0


def test_a_page_split_into_chunks_counts_once_at_its_best_rank():
    split = hits("mirror-0", "vpn-reset", "mirror-1", "vpn-reset")   # vpn-reset#0 and #1
    assert reciprocal_rank(split, "vpn-reset") == 0.5
    assert recall_at_k(split, "vpn-reset", 2) == 1.0


def test_it_compares_pages_not_chunk_ids():
    assert recall_at_k(hits("vpn-reset"), "vpn-reset#0", 1) == 0.0


@pytest.mark.parametrize("k", [0, -1])
def test_bad_k(k):
    with pytest.raises(ValueError):
        recall_at_k(WORKED, "vpn-reset", k)


def test_mean():
    assert mean([1.0, 0.0, 0.5]) == 0.5
    assert mean([]) == 0.0
