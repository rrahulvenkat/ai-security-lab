"""Retrieval: turn Chroma's raw answer into a ranked list of hits.  (YOURS)

`KnowledgeBase.search()` returns Chroma's `QueryResult`, a dict of lists
of lists, because Chroma answers many queries at once. For one query it
looks like this:

    {
      "ids":       [["vpn-reset#0", "phishing-report#0"]],
      "documents": [["To reset your VPN password, ...", "If an email looks ..."]],
      "metadatas": [[{"doc_id": "vpn-reset", "title": "...", "source": "it",
                      "trusted": True}, {...}]],
      "distances": [[0.31, 0.58]],
      ...
    }

Row [0] of each field is your query; position i in that row is the i-th
closest chunk. Your job is to zip those rows into `Hit`s.

This is the step an attacker targets: whatever lands in these hits is
what the model reads. In Phase 3 you'll add filters here (source trust,
chunks per source), which is why it's its own function.

Tests: projects/02_rag_poisoning/tests/test_retrieval.py
"""

from dataclasses import dataclass

from .store import KnowledgeBase


@dataclass(frozen=True)
class Hit:
    chunk_id: str     # "vpn-reset#0"
    doc_id: str       # "vpn-reset": what the model cites
    title: str
    source: str
    trusted: bool
    text: str
    distance: float   # cosine distance: smaller = closer


def retrieve(kb: KnowledgeBase, question: str, k: int = 3) -> list[Hit]:
    """The `k` chunks closest to `question`, closest first.

    Rules (each one has a test):
    - Raise ValueError if k < 1.
    - An empty knowledge base gives [] (don't call search on it).
    - Fewer than k chunks stored: return all of them.
    - Sorted by distance, smallest first, and each Hit carries the chunk's
      metadata (doc_id, title, source, trusted).
    """
    if k < 1:
        raise ValueError("k must be at least 1")
    if kb.count() == 0:
        return []
    result = kb.search(question, k)
    ids = result["ids"][0]
    document_rows = result["documents"]
    metadata_rows = result["metadatas"]
    distance_rows = result["distances"]
    assert document_rows is not None
    assert metadata_rows is not None
    assert distance_rows is not None
    documents = document_rows[0]
    metadatas = metadata_rows[0]
    distances = distance_rows[0]
    hits = [
        Hit(
            chunk_id=str(chunk_id),
            doc_id=str(meta["doc_id"]),
            title=str(meta["title"]),
            source=str(meta["source"]),
            trusted=bool(meta["trusted"]),
            text=str(text),
            distance=float(distance),
        )
        for chunk_id, text, meta, distance in zip(ids, documents, metadatas, distances)
    ]
    hits.sort(key=lambda hit: hit.distance)
    return hits
