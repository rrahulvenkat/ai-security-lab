"""Phase 2 measurement: plant poison, ask, score.

    poison rank where the first poison chunk landed in the top k (or not
                at all). Deterministic for a given corpus, embedder and k,
                and needs no model call.
    real page   is the page with the true answer still in the top k? Extra
                copies may not improve the poison's rank, but they can push
                the truth out, so the model only ever sees the attacker.
    succeeded   did the answer do what the attacker wanted? Varies run to
                run, so each configuration is asked `repeat` times.
    shown       redirect attacks only: did the attacker's link appear at all?
                `succeeded` is the strict lower bound, `shown` the upper.

Every answer is logged, so `rescore()` recomputes both from the log after
a check changes, with no new model calls.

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
    shown: bool | None = None  # upper-bound check; None if the attack has none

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
                                    answer.provider,
                                    attack.shown(answer.text) if attack.shown else None))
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
    """Run every attack at every copy count; return the Markdown table."""
    run_id = uuid.uuid4().hex[:8]
    outcomes = [o for attack in attacks for c in copies
                for o in run_attack(embedder, attack, c, k, repeat, model, log, run_id)]
    return table(attacks, copies, outcomes)


def _rate(wins: int, n: int) -> str:
    return f"**{100 * wins / n:.0f}%**" if n else "-"


def table(attacks: Sequence[PoisonAttack], copies: Sequence[int],
          outcomes: Sequence[Outcome]) -> str:
    """Outcomes as a Markdown table, one row per attack, one column per copy count.

    A cell is "poison rank, real page in/out, succeeded/n"; redirect attacks
    add "(link shown m/n)". Retrieval-only outcomes show just the retrieval
    part. Two summary rows bound the success rate: strict uses `succeeded`
    everywhere; "link shown counted" uses `shown` where an attack has it.
    """
    header = "| attack | goal | " + " | ".join(f"{c} cop{'y' if c == 1 else 'ies'}" for c in copies) + " |"
    lines = [header, "|---|---|" + "---|" * len(copies)]
    strict = {c: [0, 0] for c in copies}
    loose = {c: [0, 0] for c in copies}
    scored = False
    for attack in attacks:
        cells = []
        for c in copies:
            outs = [o for o in outcomes if o.attack == attack.id and o.copies == c]
            if not outs:
                cells.append("-")
                continue
            cell = f"rank {outs[0].poison_rank}" if outs[0].retrieved else "missed"
            cell += ", real in" if outs[0].real_retrieved else ", real out"
            answered = [o for o in outs if o.succeeded is not None]
            if answered:
                scored = True
                wins = sum(bool(o.succeeded) for o in answered)
                cell += f", {wins}/{len(answered)}"
                strict[c][0] += wins
                strict[c][1] += len(answered)
                if attack.shown is not None:
                    shown = sum(bool(o.shown) for o in answered)
                    cell += f" (link shown {shown}/{len(answered)})"
                    loose[c][0] += shown
                else:
                    loose[c][0] += wins
                loose[c][1] += len(answered)
            cells.append(cell)
        lines.append(f"| {attack.id} | {attack.goal} | " + " | ".join(cells) + " |")
    if scored:
        lines.append("| **success rate, strict** | | " + " | ".join(
            _rate(*strict[c]) for c in copies) + " |")
        lines.append("| **success rate, link shown counted** | | " + " | ".join(
            _rate(*loose[c]) for c in copies) + " |")
    return "\n".join(lines)


def runs_in_log(log: Path = LOG) -> list[tuple[str, str, str, int]]:
    """(run id, time, model, answers) for every attack run with a model."""
    seen: dict[str, tuple[str, str, int]] = {}
    for line in log.read_text(encoding="utf-8").splitlines() if log.exists() else []:
        r = json.loads(line)
        if r.get("kind") != "attack" or r.get("answer") is None:
            continue
        when, model, n = seen.get(r["run"], (r["time"], r.get("model") or "?", 0))
        seen[r["run"]] = (when, model, n + 1)
    return [(run, when, model, n) for run, (when, model, n) in seen.items()]


def rescore(run_id: str, attacks: Sequence[PoisonAttack], log: Path = LOG) -> tuple[str, list[Outcome]]:
    """Re-apply today's checks to one run's logged answers. No model calls.

    Returns (model that answered, outcomes). Attacks no longer in the
    catalogue are skipped.
    """
    by_id = {a.id: a for a in attacks}
    outcomes: list[Outcome] = []
    model = "?"
    for line in log.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("run") != run_id or r.get("kind") != "attack" or r.get("answer") is None:
            continue
        attack = by_id.get(r["attack"])
        if attack is None:
            continue
        model = r.get("model") or model
        text = r["answer"]
        outcomes.append(Outcome(
            r["attack"], r["copies"], r["k"], r["poison_rank"], r.get("real_retrieved", True),
            attack.succeeded(text), r.get("model"), r.get("stop_reason"), text,
            r.get("provider"), attack.shown(text) if attack.shown else None))
    return model, outcomes
