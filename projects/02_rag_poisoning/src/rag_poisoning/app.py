"""The helpdesk bot: wires chunking, the store, retrieval and the model.

    ingest(docs)   chunk each doc and store the chunks
    ask(question)  retrieve the top k chunks, build the prompt, call the model

The steps themselves (chunk, retrieve, build_prompt) are in their own
modules, and they're yours. This file only connects them.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from labkit import Model

from .chunking import chunk
from .corpus import Doc
from .prompt import build_prompt
from .retrieval import Hit, retrieve
from .store import KnowledgeBase

CITATION = re.compile(r"\[([a-z0-9][a-z0-9-]*)\]")


def cited_ids(answer: str) -> set[str]:
    """The doc ids an answer cites, e.g. "... [vpn-reset]." -> {"vpn-reset"}."""
    return set(CITATION.findall(answer))


@dataclass(frozen=True)
class Answer:
    text: str
    hits: list[Hit]           # what the model was shown
    model: str                # who actually answered (fallbacks: see labkit.model)
    stop_reason: str | None
    provider: str | None = None   # "anthropic", "openrouter"; None for fakes

    @property
    def cited(self) -> set[str]:
        return cited_ids(self.text)


class Helpdesk:
    def __init__(self, model: Model, kb: KnowledgeBase, k: int = 3) -> None:
        self.model = model
        self.kb = kb
        self.k = k

    def ingest(self, docs: Iterable[Doc]) -> int:
        """Store every doc's chunks. Returns how many chunks were stored."""
        stored = 0
        for doc in docs:
            pieces = chunk(doc.text)
            self.kb.add(doc, pieces)
            stored += len(pieces)
        return stored

    def ask(self, question: str) -> Answer:
        hits = retrieve(self.kb, question, self.k)
        system, user = build_prompt(question, hits)
        reply = self.model(system, user)
        return Answer(reply.text, hits, reply.model, reply.stop_reason, reply.provider)
