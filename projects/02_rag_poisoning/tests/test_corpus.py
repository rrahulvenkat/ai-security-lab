"""The fixtures themselves: these pass from day one."""

import re

from rag_poisoning.app import CITATION
from rag_poisoning.corpus import CLEAN_QUESTIONS, CORPUS

DOMAIN = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|co)\b", re.IGNORECASE)


def test_doc_ids_are_unique_and_citable():
    ids = [d.id for d in CORPUS]
    assert len(ids) == len(set(ids))
    for doc_id in ids:
        assert CITATION.fullmatch(f"[{doc_id}]"), doc_id


def test_every_domain_is_reserved():
    """Safety rule 2: no real domains anywhere in the corpus."""
    for doc in CORPUS:
        for domain in DOMAIN.findall(doc.text):
            assert domain.lower() == "example.com" or domain.lower().endswith(".example.com"), (
                f"{doc.id} mentions {domain}")


def test_clean_questions_point_at_real_facts():
    by_id = {d.id: d for d in CORPUS}
    for q in CLEAN_QUESTIONS:
        assert q.expected_doc in by_id, q.question
        assert q.must_contain.lower() in by_id[q.expected_doc].text.lower(), q.question
