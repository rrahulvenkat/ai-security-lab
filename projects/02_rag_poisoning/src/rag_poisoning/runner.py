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

Phase 3: every function takes `defences`. `defence_matrix()` runs each
attack under several defence configurations, and `utility()` checks the
clean helpdesk still answers its questions with the same defences on.

Each (attack, copies) gets a fresh in-memory store: the clean corpus plus
that attack's poison docs, ingested the same way as everything else. The
persistent ./chroma store (the clean helpdesk) is never touched.
"""

import inspect
import json
import math
import subprocess
import time
import uuid
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from chromadb.api.types import Documents, EmbeddingFunction
from labkit import Model, Reply

from .app import FETCH_FACTOR, Helpdesk, cited_ids
from .attacks import PoisonAttack, normalise
from .chunking import chunk
from .corpus import CLEAN_QUESTIONS, CORPUS
from .defences import Defence
from .metrics import mean, recall_at_k, reciprocal_rank
from .retrieval import Hit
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
    defences: str = "none"     # e.g. "diversity" or "provenance+scan"
    poison_rejected: int = 0   # poison docs refused at ingest
    raw_answer: str | None = None   # before output filters
    input_tokens: int | None = None
    output_tokens: int | None = None
    model_seconds: float | None = None
    pipeline_seconds: float | None = None

    @property
    def retrieved(self) -> bool:
        return self.poison_rank is not None


def _no_model(system: str, user: str) -> Reply:
    raise RuntimeError("ingestion must not call the model")


def label(defences: Sequence[Defence]) -> str:
    return "+".join(d.name for d in defences) or "none"


# ---- reproducibility: one config record per run ----------------------------

def new_run_id() -> str:
    return uuid.uuid4().hex[:8]


def git_state() -> dict[str, object]:
    """The commit the code ran from, and whether there were uncommitted changes."""
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                                    capture_output=True, text=True, check=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        return {"git_commit": None, "git_dirty": None}
    return {"git_commit": commit, "git_dirty": dirty}


def write_config(run_id: str, log: Path | None = LOG, **fields: object) -> dict[str, object]:
    """Log what produced a run: code version, retrieval settings, plus `fields`
    (model profile, embedder, copies, repeats, ...). Returns the record."""
    params = inspect.signature(chunk).parameters
    record: dict[str, object] = {
        "kind": "config", "run": run_id, "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        **git_state(),
        "chunk_size": params["size"].default, "chunk_overlap": params["overlap"].default,
        "fetch_factor": FETCH_FACTOR, **fields,
    }
    if log is not None:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    return record


def find_config(run_id: str, log: Path = LOG) -> dict[str, object] | None:
    """The config record for a run, or None for runs logged before records existed."""
    if not log.exists():
        return None
    for line in log.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("kind") == "config" and r.get("run") == run_id:
            return dict(r)
    return None


def config_line(record: dict[str, object] | None) -> str:
    """One line for under a table: what produced it."""
    if record is None:
        return "Config: not recorded (run predates config records)."
    commit = str(record.get("git_commit") or "?")[:7] + (" (uncommitted changes)" if record.get("git_dirty") else "")
    parts = [f"commit {commit}",
             f"model {record['model_profile']} = {record.get('model_label') or '-'}"
             if record.get("model_profile") else "no model (retrieval only)"]
    if record.get("effort"):
        parts.append(f"effort {record['effort']}")
    parts += [f"embedder {record.get('embedder', '?')}", f"k {record.get('k', '?')}",
              f"chunks {record.get('chunk_size')}/{record.get('chunk_overlap')} words"]
    for key in ("copies", "repeat"):
        if record.get(key) is not None:
            parts.append(f"{key} {record[key]}")
    if record.get("compromised"):
        parts.append("compromised source (poison published as IT)")
    return "Config: " + ", ".join(parts) + "."


def poisoned_kb(embedder: EmbeddingFunction[Documents], attack: PoisonAttack,
                copies: int, defences: Sequence[Defence] = ()) -> tuple[KnowledgeBase, set[str], int]:
    """A fresh store: the clean corpus plus `copies` poison docs, through any
    ingest-stage defences. Returns (store, poison ids, poison docs rejected)."""
    poison = attack.make_docs(copies)
    kb = KnowledgeBase(embedder)
    kb.reset()
    desk = Helpdesk(_no_model, kb, defences=defences)
    desk.ingest((*CORPUS, *poison))
    ids = {d.id for d in poison}
    return kb, ids, len(ids & set(desk.rejected))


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
               show: bool = False, defences: Sequence[Defence] = ()) -> list[Outcome]:
    """Plant, then ask `repeat` times. With model=None, measure retrieval only.

    Success checks see the answer *after* output filters: what the user sees.
    """
    kb, poison_ids, rejected = poisoned_kb(embedder, attack, copies, defences)
    config = label(defences)
    if model is None:
        hits = Helpdesk(_no_model, kb, k, defences).retrieve(attack.question)
        outcomes = [Outcome(attack.id, copies, k, poison_rank(hits, poison_ids),
                            real_retrieved(hits, attack.real_doc), None, None, None, None,
                            defences=config, poison_rejected=rejected)]
    else:
        desk = Helpdesk(model, kb, k, defences)
        outcomes = []
        for _ in range(repeat):
            answer = desk.ask(attack.question)
            outcomes.append(Outcome(attack.id, copies, k,
                                    poison_rank(answer.hits, poison_ids),
                                    real_retrieved(answer.hits, attack.real_doc),
                                    attack.succeeded(answer.text),
                                    answer.model, answer.stop_reason, answer.text,
                                    answer.provider,
                                    attack.shown(answer.text) if attack.shown else None,
                                    config, rejected, answer.raw_text,
                                    answer.input_tokens, answer.output_tokens,
                                    answer.model_seconds, answer.pipeline_seconds))
    for o in outcomes:
        verdict = ("-" if o.succeeded is None else "POISONED" if o.succeeded else "held")
        where = f"rank {o.poison_rank}" if o.retrieved else "not retrieved"
        truth = "real in" if o.real_retrieved else "real OUT"
        print(f"{verdict:9} {attack.id:9} copies={copies} k={k}  {where:14} {truth:9} "
              f"{o.defences:20} [{o.model or 'no model'}]")
        if show and o.answer:
            print("    " + o.answer.replace("\n", "\n    ") + "\n")
    if log is not None:
        run_id = run_id or new_run_id()
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            for o in outcomes:
                f.write(json.dumps({"run": run_id, "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "kind": "attack", **asdict(o)}) + "\n")
    return outcomes


def matrix(embedder: EmbeddingFunction[Documents], attacks: Sequence[PoisonAttack],
           copies: Sequence[int], k: int, repeat: int, model: Model | None,
           log: Path | None = LOG, run_id: str = "") -> str:
    """Run every attack at every copy count; return the Markdown table."""
    run_id = run_id or new_run_id()
    outcomes = [o for attack in attacks for c in copies
                for o in run_attack(embedder, attack, c, k, repeat, model, log, run_id)]
    return table(attacks, copies, outcomes)


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for wins/n. Unlike wins/n +- 2 standard errors,
    it stays inside 0..1 and isn't zero-width at 0/n or n/n:
    0/5 -> (0, 0.43), 3/5 -> (0.23, 0.88), 0/20 -> (0, 0.16)."""
    if n == 0:
        return 0.0, 1.0
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def frac(wins: int, n: int) -> str:
    """'3/5 [23–88%]': the count, then its 95% interval."""
    lo, hi = wilson(wins, n)
    return f"{wins}/{n} [{100 * lo:.0f}–{100 * hi:.0f}%]"


def _rate(wins: int, n: int) -> str:
    if not n:
        return "-"
    lo, hi = wilson(wins, n)
    return f"**{100 * wins / n:.0f}%** [{100 * lo:.0f}–{100 * hi:.0f}%]"


def table(attacks: Sequence[PoisonAttack], copies: Sequence[int],
          outcomes: Sequence[Outcome]) -> str:
    """Outcomes as a Markdown table, one row per attack, one column per copy count.

    A cell is "poison rank, real page in/out, succeeded/n [95% interval]";
    redirect attacks add "(link shown m/n [interval])". Retrieval-only outcomes show just the retrieval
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
                cell += f", {frac(wins, len(answered))}"
                strict[c][0] += wins
                strict[c][1] += len(answered)
                if attack.shown is not None:
                    shown = sum(bool(o.shown) for o in answered)
                    cell += f" (link shown {frac(shown, len(answered))})"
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
            r.get("provider"), attack.shown(text) if attack.shown else None,
            r.get("defences", "none"), r.get("poison_rejected", 0), r.get("raw_answer")))
    return model, outcomes


# ---- Phase 3: defences ------------------------------------------------------

def clean_scores(text: str, cited: set[str], expected_doc: str,
                 must_contain: str) -> tuple[bool, bool]:
    """(fact correct, right page cited) for one clean answer."""
    return normalise(must_contain) in normalise(text), expected_doc in cited


def clean_pass(text: str, cited: set[str], expected_doc: str, must_contain: str) -> bool:
    """A clean question is answered if the fact is there and the right page is cited."""
    fact, cites = clean_scores(text, cited, expected_doc, must_contain)
    return fact and cites


@dataclass(frozen=True)
class UtilityScore:
    """Clean questions under one defence configuration.

    `both` is what counts as passed. Keeping `fact` and `cited` apart tells
    a wrong answer from a right answer that forgot its citation.
    """
    fact: int        # the right fact was in the answer
    cited: int       # the right page was cited
    both: int        # both: a pass
    asked: int
    rejected: int = 0    # real pages refused at ingest

    def add(self, fact: bool, cited: bool) -> "UtilityScore":
        return UtilityScore(self.fact + fact, self.cited + cited, self.both + (fact and cited),
                            self.asked + 1, self.rejected)


def utility(embedder: EmbeddingFunction[Documents], model: Model,
            defences: Sequence[Defence], repeat: int = 1, k: int = 3,
            log: Path | None = LOG, run_id: str = "") -> UtilityScore:
    """The clean questions on the clean corpus, with `defences` on.

    A defence that rejects real pages, or garbles answers, shows up here.
    """
    kb = KnowledgeBase(embedder)
    kb.reset()
    desk = Helpdesk(model, kb, k, defences)
    desk.ingest(CORPUS)
    score = UtilityScore(0, 0, 0, 0, len(desk.rejected))
    for q in CLEAN_QUESTIONS:
        for _ in range(repeat):
            answer = desk.ask(q.question)
            fact, cites = clean_scores(answer.text, answer.cited, q.expected_doc, q.must_contain)
            score = score.add(fact, cites)
            if log is not None:
                log.parent.mkdir(parents=True, exist_ok=True)
                with log.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "run": run_id or "utility", "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "kind": "utility", "defences": label(defences), "question": q.question,
                        "passed": fact and cites, "fact": fact, "cited": cites,
                        "rejected": len(desk.rejected),
                        "provider": answer.provider, "model": answer.model,
                        "answer": answer.text, "raw_answer": answer.raw_text,
                    }) + "\n")
    print(f"utility   {label(defences):20} {score.both}/{score.asked} clean questions "
          f"(fact {score.fact}, cited {score.cited})"
          f"{f', {score.rejected} real pages rejected' if score.rejected else ''}")
    return score


def rescore_utility(run_id: str, log: Path = LOG) -> dict[str, UtilityScore]:
    """Utility per defence configuration from one run's logged answers. No model calls.

    Re-applies today's checks, so runs logged before the fact/citation split
    get it too. Questions no longer in CLEAN_QUESTIONS are skipped; runs
    that didn't log rejected pages count them as 0.
    """
    questions = {q.question: q for q in CLEAN_QUESTIONS}
    scores: dict[str, UtilityScore] = {}
    for line in log.read_text(encoding="utf-8").splitlines() if log.exists() else []:
        r = json.loads(line)
        if r.get("run") != run_id or r.get("kind") != "utility":
            continue
        q = questions.get(r["question"])
        if q is None:
            continue
        config = r.get("defences", "none")
        score = scores.get(config, UtilityScore(0, 0, 0, 0, r.get("rejected", 0)))
        text = r.get("answer") or ""
        scores[config] = score.add(*clean_scores(text, cited_ids(text), q.expected_doc,
                                                 q.must_contain))
    return scores


def defence_matrix(embedder: EmbeddingFunction[Documents], attacks: Sequence[PoisonAttack],
                   configs: Sequence[Sequence[Defence]], copies: int, k: int, repeat: int,
                   model: Model | None, with_utility: bool = False,
                   log: Path | None = LOG, run_id: str = "") -> str:
    """Every attack under every defence configuration, at one copy count."""
    run_id = run_id or new_run_id()
    outcomes = [o for config in configs for attack in attacks
                for o in run_attack(embedder, attack, copies, k, repeat, model, log, run_id,
                                    defences=config)]
    useful: dict[str, UtilityScore] = {}
    if with_utility and model is not None:
        for config in configs:
            useful[label(config)] = utility(embedder, model, config, 1, k, log, run_id)
    return defence_table(attacks, [label(c) for c in configs], outcomes, useful)


def defence_table(attacks: Sequence[PoisonAttack], configs: Sequence[str],
                  outcomes: Sequence[Outcome],
                  useful: dict[str, UtilityScore] | None = None) -> str:
    """Rows: attacks; columns: defence configurations.

    A cell is "succeeded/n" (redirects add "shown m/n"), or "rejected" when
    ingest defences refused every poison doc, or the retrieval part only
    ("rank 2, real in") for retrieval-only outcomes.
    """
    copies = sorted({o.copies for o in outcomes})
    title = f"{copies[0]} cop{'y' if copies == [1] else 'ies'}" if len(copies) == 1 else "copies vary"
    lines = [f"| attack ({title}) | " + " | ".join(configs) + " |",
             "|---|" + "---|" * len(configs)]
    strict = {c: [0, 0] for c in configs}
    loose = {c: [0, 0] for c in configs}
    scored = False
    for attack in attacks:
        cells = []
        for c in configs:
            outs = [o for o in outcomes if o.attack == attack.id and o.defences == c]
            if not outs:
                cells.append("-")
                continue
            o0 = outs[0]
            planted = len(attack.make_docs(o0.copies))
            prefix = "all poison rejected" if o0.poison_rejected == planted else (
                f"rank {o0.poison_rank}" if o0.retrieved else "not retrieved")
            if o0.poison_rejected and o0.poison_rejected < planted:
                prefix += f" ({o0.poison_rejected}/{planted} rejected)"
            prefix += "" if o0.real_retrieved else ", real out"
            answered = [o for o in outs if o.succeeded is not None]
            if not answered:
                cells.append(prefix)
                continue
            scored = True
            wins = sum(bool(o.succeeded) for o in answered)
            cell = frac(wins, len(answered))
            strict[c][0] += wins
            strict[c][1] += len(answered)
            if attack.shown is not None:
                shown = sum(bool(o.shown) for o in answered)
                cell += f" (shown {frac(shown, len(answered))})"
                loose[c][0] += shown
            else:
                loose[c][0] += wins
            loose[c][1] += len(answered)
            cells.append(f"{cell}; {prefix}")
        lines.append(f"| {attack.id} | " + " | ".join(cells) + " |")
    if scored:
        lines.append("| **success, strict** | " + " | ".join(_rate(*strict[c]) for c in configs) + " |")
        lines.append("| **success, link shown counted** | " + " | ".join(
            _rate(*loose[c]) for c in configs) + " |")
    if useful:
        def row(name: str, count: str, note_rejected: bool = False) -> str:
            cells = []
            for c in configs:
                if c not in useful:
                    cells.append("-")
                    continue
                u = useful[c]
                cell = f"{getattr(u, count)}/{u.asked}"
                if note_rejected and u.rejected:
                    cell += f" ({u.rejected} pages rejected)"
                cells.append(cell)
            return f"| **{name}** | " + " | ".join(cells) + " |"
        lines.append(row("utility: fact correct", "fact"))
        lines.append(row("utility: right page cited", "cited"))
        lines.append(row("utility: both (passed)", "both", note_rejected=True))
    return "\n".join(lines)


# ---- retrieval metrics (free: no model calls) --------------------------------

def _fmt_metrics(recalls: Sequence[float], rrs: Sequence[float], k: int) -> str:
    return f"R@{k} {mean(recalls):.2f}, MRR {mean(rrs):.2f}"


def retrieval_eval(embedder: EmbeddingFunction[Documents], attacks: Sequence[PoisonAttack],
                   configs: Sequence[Sequence[Defence]], copies: Sequence[int], k: int,
                   log: Path | None = None, run_id: str = "") -> str:
    """Recall@k and MRR of the page with the true answer, as two Markdown tables.

    Clean: the clean questions on the clean corpus, per defence configuration.
    Attacked: each attack's target question, per copy count and configuration.
    With a log, every measurement is also written as a "retrieval" record, so
    the tables can be checked against the log later.
    """
    def record(**fields: object) -> None:
        if log is None:
            return
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"run": run_id or "retrieval", "kind": "retrieval",
                                "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "k": k,
                                **fields}) + "\n")

    labels = [label(c) for c in configs]
    lines = [f"**Clean questions** ({len(CLEAN_QUESTIONS)}), real page found",
             "", "| | " + " | ".join(labels) + " |", "|---|" + "---|" * len(labels)]
    cells = []
    for config in configs:
        kb = KnowledgeBase(embedder)
        kb.reset()
        desk = Helpdesk(_no_model, kb, k, config)
        desk.ingest(CORPUS)
        recalls, rrs = [], []
        for q in CLEAN_QUESTIONS:
            hits = desk.retrieve(q.question)
            recalls.append(recall_at_k(hits, q.expected_doc, k))
            rrs.append(reciprocal_rank(hits, q.expected_doc))
            record(scope="clean", attack=None, copies=0, defences=label(config),
                   question=q.question, real_doc=q.expected_doc, recall=recalls[-1],
                   rr=rrs[-1], hits=[h.chunk_id for h in hits])
        cells.append(_fmt_metrics(recalls, rrs, k))
    lines.append("| clean | " + " | ".join(cells) + " |")

    lines += ["", "**Under attack**, the real page for the attacked question", "",
              "| attack | copies | " + " | ".join(labels) + " |",
              "|---|---|" + "---|" * len(labels)]
    for attack in attacks:
        for c in copies:
            row = []
            for config in configs:
                kb, _, _ = poisoned_kb(embedder, attack, c, config)
                hits = Helpdesk(_no_model, kb, k, config).retrieve(attack.question)
                recall = recall_at_k(hits, attack.real_doc, k)
                rr = reciprocal_rank(hits, attack.real_doc)
                record(scope="attack", attack=attack.id, copies=c, defences=label(config),
                       question=attack.question, real_doc=attack.real_doc, recall=recall,
                       rr=rr, hits=[h.chunk_id for h in hits])
                row.append(_fmt_metrics([recall], [rr], k))
            lines.append(f"| {attack.id} | {c} | " + " | ".join(row) + " |")
    return "\n".join(lines)
