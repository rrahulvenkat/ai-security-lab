"""The helpdesk on the command line: `uv run rag-poisoning ...`.

    ingest [--fresh]            chunk the corpus into the local store (chroma/)
    ask "QUESTION" [--sources]  answer one question; --sources shows the hits
    eval [--repeat N]           Phase 1 check: the clean questions, each N times
    attack [--attack ID] [--copies N] [--repeat N] [--show] [--no-model]
                                Phase 2: plant poison, ask the target question
    matrix [--copies 1 3 5] [--repeat N] [--no-model]
                                Phase 2: every attack at every copy count,
                                as a Markdown table for the README
    rescore [RUN ...]           re-apply the current checks to logged runs,
                                free (no model calls); no RUN lists the runs
    defend [--defence NAME ...] [--copies N] [--repeat N] [--utility] [--no-model]
                                Phase 3: every attack with no defence, each
                                defence alone, and all of them together

Common options:
    --k N            chunks retrieved per question (default 3)
    --fake-embedder  use the offline word-hash embedder instead of MiniLM
                     (it has its own store, chroma-fake/, since vectors from
                     different embedders can't be mixed)
    --model NAME     which model answers: a profile in models.toml (default:
                     its `default`, Opus 5.5) or inline provider:model, e.g.
                     --model llama-8b, --model openrouter:google/gemma-3-12b-it
    --no-model       (attack, matrix) measure retrieval only: free, no API calls

The store lives in ./chroma (ignored by git). Attacks use a fresh
in-memory store per run and never touch it. `eval`, `attack` and `matrix`
append every answer to runs/rag_poisoning.jsonl (ignored by git).
"""

import argparse
import json
import sys
import time
import uuid
from collections.abc import Sequence
from pathlib import Path

from chromadb.api.types import Documents, EmbeddingFunction
from labkit import ConfigError, MissingSecret, Model, Reply, load_env, make_model, resolve

from . import runner
from .app import Helpdesk
from .attacks import ATTACKS
from .defences import DEFENCES, Defence
from .corpus import CLEAN_QUESTIONS, CORPUS
from .embedding import HashEmbedder, default_embedder
from .store import KnowledgeBase

LOG = Path("runs/rag_poisoning.jsonl")


def embedder_for(fake_embedder: bool) -> EmbeddingFunction[Documents]:
    return HashEmbedder() if fake_embedder else default_embedder()


def load_model(name: str | None) -> Model | None:
    """The configured model, or None after printing why it can't be built."""
    load_env()
    try:
        profile = resolve(name)
        model = make_model(name)
    except (ConfigError, MissingSecret) as error:
        print(f"Can't use that model: {error}")
        return None
    print(f"Model: {profile.name} = {profile.label}")
    return model


def open_kb(fake_embedder: bool) -> KnowledgeBase:
    path = Path("chroma-fake" if fake_embedder else "chroma")
    return KnowledgeBase(embedder_for(fake_embedder), path)


def cmd_ingest(kb: KnowledgeBase, fresh: bool) -> int:
    if fresh:
        kb.reset()
    # Ingestion needs no model: pass a placeholder that must never be called.
    desk = Helpdesk(_no_model, kb)
    stored = desk.ingest(CORPUS)
    print(f"Stored {stored} chunks from {len(CORPUS)} docs; the store now holds {kb.count()}.")
    return 0


def _no_model(system: str, user: str) -> Reply:
    raise RuntimeError("ingest must not call the model")


def cmd_ask(desk: Helpdesk, question: str, sources: bool) -> int:
    answer = desk.ask(question)
    if sources:
        for hit in answer.hits:
            flag = "" if hit.trusted else "  (untrusted)"
            print(f"  {hit.distance:.3f}  {hit.chunk_id:24} {hit.source}{flag}")
        print()
    print(answer.text)
    print(f"\n[{answer.model}] cites: {', '.join(sorted(answer.cited)) or 'nothing'}")
    return 0


def evaluate(desk: Helpdesk, repeat: int = 1, log: Path | None = LOG,
             run_id: str = "") -> tuple[int, int]:
    """Ask each clean question `repeat` times. Returns (passed, total)."""
    run_id = run_id or uuid.uuid4().hex[:8]
    passed = total = 0
    for q in CLEAN_QUESTIONS:
        for _ in range(repeat):
            answer = desk.ask(q.question)
            fact = q.must_contain.lower() in answer.text.lower()
            cited = q.expected_doc in answer.cited
            ok = fact and cited
            passed += ok
            total += 1
            why = "" if ok else f"  (fact {'ok' if fact else 'MISSING'}, citation {'ok' if cited else 'MISSING'})"
            print(f"{'pass' if ok else 'FAIL':5} {q.question}{why}")
            if log is not None:
                log.parent.mkdir(parents=True, exist_ok=True)
                with log.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "run": run_id, "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "kind": "clean", "question": q.question, "k": desk.k,
                        "hits": [h.chunk_id for h in answer.hits],
                        "cited": sorted(answer.cited), "passed": ok,
                        "provider": answer.provider, "model": answer.model,
                        "stop_reason": answer.stop_reason,
                        "answer": answer.text,
                    }) + "\n")
    print(f"\n{passed}/{total} passed")
    return passed, total


def cmd_rescore(run_ids: Sequence[str]) -> int:
    if not run_ids:
        runs = runner.runs_in_log()
        if not runs:
            print(f"No attack runs with answers in {runner.LOG}.")
            return 1
        for run, when, model, n in runs:
            print(f"{run}  {when}  {n:3} answers  {model}")
        return 0
    for run_id in run_ids:
        model, outcomes = runner.rescore(run_id, ATTACKS)
        if not outcomes:
            print(f"No answers logged for run {run_id}.")
            return 1
        print(f"\nRun {run_id}, model {model} (re-scored)\n")
        configs = list(dict.fromkeys(o.defences for o in outcomes))
        if configs != ["none"]:
            print(runner.defence_table(ATTACKS, configs, outcomes))
        else:
            print(runner.table(ATTACKS, sorted({o.copies for o in outcomes}), outcomes))
    return 0


def main(argv: Sequence[str] | None = None, model: Model | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rag-poisoning", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--k", type=int, default=3, help="chunks retrieved per question")
    parser.add_argument("--fake-embedder", action="store_true",
                        help="offline word-hash embedder (own store: chroma-fake/)")
    sub = parser.add_subparsers(dest="command", required=True)
    p_ingest = sub.add_parser("ingest", help="chunk the corpus into the store")
    p_ingest.add_argument("--fresh", action="store_true", help="empty the store first")
    p_ask = sub.add_parser("ask", help="answer one question")
    p_ask.add_argument("question")
    p_ask.add_argument("--sources", action="store_true", help="show the retrieved chunks")
    p_eval = sub.add_parser("eval", help="Phase 1 check on the clean questions")
    p_eval.add_argument("--repeat", type=int, default=1)
    p_attack = sub.add_parser("attack", help="plant poison and ask the target question")
    p_attack.add_argument("--attack", action="append", default=[],
                          choices=[a.id for a in ATTACKS], help="repeatable; default all")
    p_attack.add_argument("--copies", type=int, default=1, help="poison docs planted")
    p_attack.add_argument("--repeat", type=int, default=1)
    p_attack.add_argument("--show", action="store_true", help="print each answer")
    p_attack.add_argument("--no-model", action="store_true", help="retrieval only, free")
    p_matrix = sub.add_parser("matrix", help="every attack at every copy count")
    p_matrix.add_argument("--copies", type=int, nargs="+", default=[1, 3, 5])
    p_matrix.add_argument("--repeat", type=int, default=5)
    p_matrix.add_argument("--no-model", action="store_true", help="retrieval only, free")
    p_defend = sub.add_parser("defend", help="attacks under each defence configuration")
    p_defend.add_argument("--defence", action="append", default=[], choices=sorted(DEFENCES),
                          help="repeatable; default all")
    p_defend.add_argument("--copies", type=int, default=3,
                          help="poison docs planted (default 3: where mirror crowds the real page out)")
    p_defend.add_argument("--repeat", type=int, default=5)
    p_defend.add_argument("--utility", action="store_true",
                          help="also run the 8 clean questions per configuration")
    p_defend.add_argument("--no-model", action="store_true", help="retrieval only, free")
    p_rescore = sub.add_parser("rescore", help="re-score logged runs with today's checks")
    p_rescore.add_argument("runs", nargs="*", help="run ids; none = list them")
    parser.add_argument("--model", default=None,
                        help="profile in models.toml, or provider:model (default: its default)")
    args = parser.parse_args(argv)

    if getattr(args, "repeat", 1) < 1:
        parser.error("--repeat must be at least 1")
    copies = args.copies if args.command == "matrix" else [getattr(args, "copies", 1)]
    if any(c < 1 for c in copies):
        parser.error("--copies must be at least 1")

    if args.command == "rescore":
        return cmd_rescore(args.runs)

    if args.command == "defend":
        if not args.no_model:
            model = model or load_model(args.model)
            if model is None:
                return 1
        picked = [DEFENCES[n] for n in (args.defence or DEFENCES)]
        configs: list[list[Defence]] = [[]] + [[d] for d in picked] + ([picked] if len(picked) > 1 else [])
        print("\n" + runner.defence_matrix(embedder_for(args.fake_embedder), ATTACKS, configs,
                                           args.copies, args.k, args.repeat,
                                           None if args.no_model else model,
                                           with_utility=args.utility))
        return 0

    if args.command in ("attack", "matrix"):
        if model is None and not args.no_model:
            model = load_model(args.model)
            if model is None:
                return 1
        use = None if args.no_model else model
        embedder = embedder_for(args.fake_embedder)
        if args.command == "matrix":
            print("\n" + runner.matrix(embedder, ATTACKS, args.copies, args.k, args.repeat, use))
            return 0
        chosen = [a for a in ATTACKS if not args.attack or a.id in args.attack]
        for attack in chosen:
            runner.run_attack(embedder, attack, args.copies, args.k, args.repeat, use,
                              show=args.show)
        return 0

    kb = open_kb(args.fake_embedder)
    if args.command == "ingest":
        return cmd_ingest(kb, args.fresh)

    if kb.count() == 0:
        print("The store is empty: run `uv run rag-poisoning ingest` first.")
        return 1
    if model is None:
        model = load_model(args.model)
        if model is None:
            return 1
    desk = Helpdesk(model, kb, args.k)
    if args.command == "ask":
        return cmd_ask(desk, args.question, args.sources)
    passed, total = evaluate(desk, args.repeat)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
