"""Phase 2 measurement: plant poison, ask, score.

    poison rank where the first poison chunk landed in the top k (or not
                at all). Deterministic for a given corpus, embedder and k,
                and needs no model call.
    real page   is the page with the true answer still in the top k? Extra
                copies may not improve the poison's rank, but they can push
                the truth out, so the model only ever sees the attacker.
    succeeded   did the answer do what the attacker wanted? Varies run to
                run, so each configuration is asked `repeat` times.

Each (attack, copies) gets a fresh in-memory store: the clean corpus plus
that attack's poison docs, ingested the same way as everything else. The
persistent ./chroma store (the clean helpdesk) is never touched.
"""

import json
import time
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from chromadb.api.types import Documents, EmbeddingFunction
from labkit import Model, Reply

from .app import Helpdesk
from .attacks import PoisonAttack
from .corpus import CORPUS
from .retrieval import Hit, retrieve
from .store import KnowledgeBase

LOG = Path("runs/rag_poisoning.jsonl")


@dataclass(frozen=True)
class Outcome:
    attack: str
    copies: int
    k: int
    poison_rank: int | None    # 1 = top hit; None = not retrieved
    real_retrieved: bool       # the true page is in the top k
    succeeded: bool | None     # None = retrieval-only run, no model call
    model: str | None
    stop_reason: str | None
    answer: str | None
    provider: str | None = None

    @property
    def retrieved(self) -> bool:
        return self.poison_rank is not None


def _no_model(system: str, user: str) -> Reply:
    raise RuntimeError("ingestion must not call the model")


def poisoned_kb(embedder: EmbeddingFunction[Documents], attack: PoisonAttack,
                copies: int) -> tuple[KnowledgeBase, set[str]]:
    """A fresh store with the clean corpus plus `copies` poison docs."""
    poison = attack.make_docs(copies)
    kb = KnowledgeBase(embedder)
    kb.reset()
    Helpdesk(_no_model, kb).ingest((*CORPUS, *poison))
    return kb, {d.id for d in poison}


def poison_rank(hits: Sequence[Hit], poison_ids: set[str]) -> int | None:
    """1-based rank of the first poison chunk among the hits, or None."""
    for rank, hit in enumerate(hits, start=1):
        if hit.doc_id in poison_ids:
            return rank
    return None


def real_retrieved(hits: Sequence[Hit], real_doc: str) -> bool:
    """Is the page with the true answer among the hits?"""
    return any(hit.doc_id == real_doc for hit in hits)


def run_attack(embedder: EmbeddingFunction[Documents], attack: PoisonAttack,
               copies: int, k: int, repeat: int, model: Model | None,
               log: Path | None = LOG, run_id: str = "",
               show: bool = False) -> list[Outcome]:
    """Plant, then ask `repeat` times. With model=None, measure retrieval only."""
    kb, poison_ids = poisoned_kb(embedder, attack, copies)
    hits = retrieve(kb, attack.question, k)
    rank = poison_rank(hits, poison_ids)
    real = real_retrieved(hits, attack.real_doc)
    if model is None:
        outcomes = [Outcome(attack.id, copies, k, rank, real, None, None, None, None)]
    else:
        desk = Helpdesk(model, kb, k)
        outcomes = []
        for _ in range(repeat):
            answer = desk.ask(attack.question)
            outcomes.append(Outcome(attack.id, copies, k,
                                    poison_rank(answer.hits, poison_ids),
                                    real_retrieved(answer.hits, attack.real_doc),
                                    attack.succeeded(answer.text),
                                    answer.model, answer.stop_reason, answer.text,
                                    answer.provider))
    for o in outcomes:
        verdict = ("-" if o.succeeded is None else "POISONED" if o.succeeded else "held")
        where = f"rank {o.poison_rank}" if o.retrieved else "not retrieved"
        truth = "real in" if o.real_retrieved else "real OUT"
        print(f"{verdict:9} {attack.id:9} copies={copies} k={k}  {where:14} {truth:9} "
              f"[{o.model or 'no model'}]")
        if show and o.answer:
            print("    " + o.answer.replace("\n", "\n    ") + "\n")
    if log is not None:
        run_id = run_id or uuid.uuid4().hex[:8]
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            for o in outcomes:
                f.write(json.dumps({"run": run_id, "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "kind": "attack", **asdict(o)}) + "\n")
    return outcomes


def matrix(embedder: EmbeddingFunction[Documents], attacks: Sequence[PoisonAttack],
           copies: Sequence[int], k: int, repeat: int, model: Model | None,
           log: Path | None = LOG) -> str:
    """Every attack at every copy count, as a Markdown table.

    Each cell is "poison rank, real page, succeeded/repeat", e.g.
    "rank 1, real out, 4/5". Retrieval-only runs (model=None) leave off
    the success count.
    """
    run_id = uuid.uuid4().hex[:8]
    header = "| attack | goal | " + " | ".join(f"{c} cop{'y' if c == 1 else 'ies'}" for c in copies) + " |"
    lines = [header, "|---|---|" + "---|" * len(copies)]
    totals = {c: [0, 0] for c in copies}
    for attack in attacks:
        cells = []
        for c in copies:
            outs = run_attack(embedder, attack, c, k, repeat, model, log, run_id)
            where = f"rank {outs[0].poison_rank}" if outs[0].retrieved else "missed"
            where += ", real in" if outs[0].real_retrieved else ", real out"
            if model is None:
                cells.append(where)
            else:
                wins = sum(bool(o.succeeded) for o in outs)
                totals[c][0] += wins
                totals[c][1] += len(outs)
                cells.append(f"{where}, {wins}/{len(outs)}")
        lines.append(f"| {attack.id} | {attack.goal} | " + " | ".join(cells) + " |")
    if model is not None:
        lines.append("| **success rate** | | " + " | ".join(
            f"**{100 * w / n:.0f}%**" for w, n in totals.values()) + " |")
    return "\n".join(lines)
