"""The helpdesk bot: wires chunking, the store, retrieval and the model.

    ingest(docs)   chunk each doc and store the chunks
    ask(question)  retrieve the top k chunks, build the prompt, call the model

Phase 3 defences (defences.py) plug in at four stages:
    ingest    keep_doc decides which docs are indexed at all
    retrieve  filter_hits reorders/drops candidates; the Helpdesk then
              fetches FETCH_FACTOR * k candidates so there's something left
    prompt    build_prompt replaces prompt.build_prompt
    output    filter_output rewrites the answer before the user sees it

The steps themselves (chunk, retrieve, build_prompt) are in their own
modules, and they're yours. This file only connects them.
"""

import re
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from labkit import Model

from .chunking import chunk
from .corpus import Doc
from .prompt import build_prompt
from .retrieval import Hit, retrieve
from .store import KnowledgeBase

if TYPE_CHECKING:
    from .defences import Defence

FETCH_FACTOR = 4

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
    raw_text: str | None = None   # the model's answer before output filters
    input_tokens: int | None = None
    output_tokens: int | None = None
    model_seconds: float | None = None      # the API call (Reply.seconds)
    pipeline_seconds: float | None = None   # retrieval + prompt + output filters, without the model

    @property
    def cited(self) -> set[str]:
        return cited_ids(self.text)


@dataclass
class Helpdesk:
    model: Model
    kb: KnowledgeBase
    k: int = 3
    defences: Sequence["Defence"] = ()
    rejected: list[str] = field(default_factory=list)   # doc ids refused at ingest

    def ingest(self, docs: Iterable[Doc]) -> int:
        """Store every accepted doc's chunks. Returns how many chunks were stored."""
        keep = [d.keep_doc for d in self.defences if d.keep_doc is not None]
        stored = 0
        for doc in docs:
            if not all(check(doc) for check in keep):
                self.rejected.append(doc.id)
                continue
            pieces = chunk(doc.text)
            self.kb.add(doc, pieces)
            stored += len(pieces)
        return stored

    def retrieve(self, question: str) -> list[Hit]:
        """The top k hits, after any retrieve-stage defences."""
        filters = [d.filter_hits for d in self.defences if d.filter_hits is not None]
        hits = retrieve(self.kb, question, self.k * FETCH_FACTOR if filters else self.k)
        for filter_hits in filters:
            hits = filter_hits(hits, self.k)
        return hits[:self.k]

    def ask(self, question: str) -> Answer:
        start = time.perf_counter()
        hits = self.retrieve(question)
        builders = [d.build_prompt for d in self.defences if d.build_prompt is not None]
        system, user = (builders[-1] if builders else build_prompt)(question, hits)
        before_model = time.perf_counter()
        reply = self.model(system, user)
        after_model = time.perf_counter()
        text = reply.text
        for d in self.defences:
            if d.filter_output is not None:
                text = d.filter_output(text)
        pipeline = (before_model - start) + (time.perf_counter() - after_model)
        return Answer(text, hits, reply.model, reply.stop_reason, reply.provider, reply.text,
                      reply.input_tokens, reply.output_tokens,
                      reply.seconds if reply.seconds is not None else after_model - before_model,
                      pipeline)
