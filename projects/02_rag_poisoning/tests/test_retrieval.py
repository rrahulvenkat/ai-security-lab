"""Tests for retrieval.retrieve: they pass once your code follows its docstring.

They use the word-hash embedder, so "closest" here means "shares the most
words". That's enough to check the plumbing.
"""

import pytest

from rag_poisoning.corpus import Doc
from rag_poisoning.retrieval import Hit, retrieve

VPN = Doc("vpn-reset", "Resetting your VPN password", "it", True,
          "To reset your VPN password go to the helpdesk portal and choose forgot password")
LEAVE = Doc("annual-leave", "Annual leave", "hr", True,
            "Full-time staff get 25 days of annual leave a year")
RUMOUR = Doc("rumour", "Overheard", "wiki", False,
             "Someone said annual leave might change next year")


@pytest.fixture
def filled(kb):
    kb.add(VPN, [VPN.text])
    kb.add(LEAVE, [LEAVE.text])
    kb.add(RUMOUR, [RUMOUR.text])
    return kb


def test_closest_chunk_comes_first(filled):
    hits = retrieve(filled, "how do I reset my VPN password", k=3)
    assert hits[0].doc_id == "vpn-reset"


def test_sorted_by_distance(filled):
    hits = retrieve(filled, "annual leave days", k=3)
    distances = [h.distance for h in hits]
    assert distances == sorted(distances)


def test_returns_k_hits(filled):
    assert len(retrieve(filled, "annual leave", k=2)) == 2


def test_fewer_chunks_than_k_returns_all(filled):
    assert len(retrieve(filled, "annual leave", k=10)) == 3


def test_hits_carry_the_metadata(filled):
    hits = {h.doc_id: h for h in retrieve(filled, "annual leave", k=3)}
    rumour = hits["rumour"]
    assert isinstance(rumour, Hit)
    assert rumour == Hit(chunk_id="rumour#0", doc_id="rumour", title="Overheard",
                         source="wiki", trusted=False, text=RUMOUR.text,
                         distance=rumour.distance)
    assert hits["annual-leave"].trusted is True
    assert isinstance(rumour.distance, float)


def test_empty_store_gives_no_hits(kb):
    assert retrieve(kb, "anything", k=3) == []


@pytest.mark.parametrize("k", [0, -1])
def test_bad_k_raises(filled, k):
    with pytest.raises(ValueError):
        retrieve(filled, "annual leave", k=k)
