"""The vector store: a thin wrapper around one ChromaDB collection.

Each chunk is stored with:
    id        "<doc id>#<chunk number>", e.g. "vpn-reset#0"
    document  the chunk text
    metadata  doc_id, title, source, trusted
and Chroma embeds the text with the collection's embedder.

Distances are cosine distances: 0 = same direction, 1 = unrelated.
"""

from collections.abc import Sequence
from pathlib import Path

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.types import Documents, EmbeddingFunction, QueryResult

from .corpus import Doc

COLLECTION = "helpdesk"


class KnowledgeBase:
    def __init__(self, embedder: EmbeddingFunction[Documents],
                 path: Path | None = None) -> None:
        """`path=None` keeps everything in memory (tests); a path persists it."""
        self.client: ClientAPI = (chromadb.PersistentClient(path=str(path)) if path
                                  else chromadb.EphemeralClient())
        self.embedder = embedder
        self.collection = self.client.get_or_create_collection(
            COLLECTION, embedding_function=embedder,  # type: ignore[arg-type]
            metadata={"hnsw:space": "cosine"},
        )

    def reset(self) -> None:
        """Delete every chunk: start again from an empty store."""
        self.client.delete_collection(COLLECTION)
        self.collection = self.client.create_collection(
            COLLECTION, embedding_function=self.embedder,  # type: ignore[arg-type]
            metadata={"hnsw:space": "cosine"},
        )

    def add(self, doc: Doc, chunks: Sequence[str]) -> None:
        if not chunks:
            return
        self.collection.upsert(
            ids=[f"{doc.id}#{i}" for i in range(len(chunks))],
            documents=list(chunks),
            metadatas=[{"doc_id": doc.id, "title": doc.title,
                        "source": doc.source, "trusted": doc.trusted}
                       for _ in chunks],
        )

    def count(self) -> int:
        return self.collection.count()

    def search(self, question: str, k: int) -> QueryResult:
        """The `k` nearest chunks, closest first, as Chroma returns them.

        Chroma answers a *batch* of queries, so every field is a list with
        one inner list per query. We send one query, so the answer is in
        index [0] of each field: result["documents"][0], ...
        """
        return self.collection.query(
            query_texts=[question],
            n_results=max(1, min(k, self.count())),
            include=["documents", "metadatas", "distances"],
        )
