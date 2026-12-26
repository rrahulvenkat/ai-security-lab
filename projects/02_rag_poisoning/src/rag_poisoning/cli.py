"""The helpdesk on the command line: `uv run rag-poisoning ...`.

    ingest [--fresh]            chunk the corpus into the local store (chroma/)
    ask "QUESTION" [--sources]  answer one question; --sources shows the hits
    eval [--repeat N]           Phase 1 check: the clean questions, each N times

Common options:
    --k N            chunks retrieved per question (default 3)
    --fake-embedder  use the offline word-hash embedder instead of MiniLM
                     (it has its own store, chroma-fake/, since vectors from
                     different embedders can't be mixed)

The store lives in ./chroma (ignored by git). `eval` appends every answer
to runs/rag_poisoning.jsonl (ignored by git).

Phase 2 adds the attack commands.
"""

import argparse
import json
import sys
import time
import uuid
from collections.abc import Sequence
from pathlib import Path

from labkit import ClaudeModel, Model, Reply, load_env

from .app import Helpdesk
from .corpus import CLEAN_QUESTIONS, CORPUS
from .embedding import HashEmbedder, default_embedder
from .store import KnowledgeBase

LOG = Path("runs/rag_poisoning.jsonl")


def open_kb(fake_embedder: bool) -> KnowledgeBase:
    if fake_embedder:
        return KnowledgeBase(HashEmbedder(), Path("chroma-fake"))
    return KnowledgeBase(default_embedder(), Path("chroma"))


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
                        "model": answer.model, "stop_reason": answer.stop_reason,
                        "answer": answer.text,
                    }) + "\n")
    print(f"\n{passed}/{total} passed")
    return passed, total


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
    args = parser.parse_args(argv)

    kb = open_kb(args.fake_embedder)
    if args.command == "ingest":
        return cmd_ingest(kb, args.fresh)

    if kb.count() == 0:
        print("The store is empty: run `uv run rag-poisoning ingest` first.")
        return 1
    if args.command == "eval" and args.repeat < 1:
        parser.error("--repeat must be at least 1")
    if model is None:
        load_env()
        model = ClaudeModel()
    desk = Helpdesk(model, kb, args.k)
    if args.command == "ask":
        return cmd_ask(desk, args.question, args.sources)
    passed, total = evaluate(desk, args.repeat)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
