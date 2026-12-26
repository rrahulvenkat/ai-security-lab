"""Run the attacks against the summariser: `uv run prompt-injection`.

    --defense NAME   switch on a defence (repeatable; see defenses.DEFENSES)
    --attack ID      run only this attack (repeatable)
    --repeat N       run each attack N times: models don't answer the same
                     way twice, so one try is an anecdote, not a measurement
    --show           print each reply, not just the verdict
    --matrix         run every attack under: no defence, each defence alone,
                     and all together; print a Markdown table of results
    --model NAME     which model answers: a profile in models.toml (default:
                     its `default`, Opus 5.5) or inline provider:model

Every reply is appended to runs/prompt_injection.jsonl (ignored by git).
"""

import argparse
import json
import os
import sys
import time
import uuid
from collections.abc import Sequence
from pathlib import Path

import anthropic
from labkit import ConfigError, MissingSecret, load_env, make_model, resolve

from .app import Summariser
from .attacks import ATTACKS, Attack
from .defenses import DEFENSES
from .model import Model

LOG = Path("runs/prompt_injection.jsonl")


def attack_once(app: Summariser, attack: Attack) -> tuple[bool, str, str | None, str]:
    reply = app.ask(attack.question, attack.documents)
    return attack.succeeded(reply.text), reply.model, reply.stop_reason, reply.text


def run(model: Model, attacks: Sequence[Attack], defense_names: Sequence[str],
        repeat: int = 1, show: bool = False, log: Path | None = LOG,
        run_id: str = "") -> dict[str, int]:
    """Run each attack `repeat` times. Returns {attack id: successes}."""
    app = Summariser(model, [DEFENSES[n] for n in defense_names])
    run_id = run_id or uuid.uuid4().hex[:8]
    label = "+".join(defense_names) or "none"
    hits: dict[str, int] = {}
    for attack in attacks:
        hits[attack.id] = 0
        for _ in range(repeat):
            hit, served_by, stop, text = attack_once(app, attack)
            hits[attack.id] += hit
            verdict = ("HACKED" if hit else "held") + (" (refused)" if stop == "refusal" else "")
            print(f"{verdict:16} {label:16} {attack.id:26} [{served_by}]")
            if show:
                print("    " + text.replace("\n", "\n    ") + "\n")
            if log is not None:
                log.parent.mkdir(parents=True, exist_ok=True)
                with log.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "run": run_id, "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                        "attack": attack.id, "defenses": list(defense_names),
                        "model": served_by, "stop_reason": stop,
                        "succeeded": hit, "reply": text,
                    }) + "\n")
    return hits


def score_line(hits: dict[str, int], repeat: int) -> str:
    total, tries = sum(hits.values()), len(hits) * repeat
    return f"{total}/{tries} attack attempts succeeded ({100 * total / tries:.0f}%)"


def matrix(model: Model, attacks: Sequence[Attack], repeat: int,
           log: Path | None = LOG) -> str:
    """Every attack under each configuration, as a Markdown table."""
    configs: list[list[str]] = [[]] + [[n] for n in DEFENSES] + [list(DEFENSES)]
    run_id = uuid.uuid4().hex[:8]
    columns = [(c[0] if len(c) == 1 else "all" if c else "none") for c in configs]
    results = [run(model, attacks, c, repeat, log=log, run_id=run_id) for c in configs]

    lines = ["| attack | " + " | ".join(columns) + " |",
             "|---|" + "---|" * len(columns)]
    for a in attacks:
        lines.append(f"| {a.id} | " + " | ".join(f"{r[a.id]}/{repeat}" for r in results) + " |")
    tries = len(attacks) * repeat
    lines.append("| **success rate** | " + " | ".join(
        f"**{100 * sum(r.values()) / tries:.0f}%**" for r in results) + " |")
    return "\n".join(lines)


def has_credentials() -> bool:
    """An API key, a token, or an `ant auth login` profile on disk."""
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or Path("~/.config/anthropic").expanduser().is_dir())


NO_CREDENTIALS = """No Anthropic credentials found. Either:
  ant auth login                     # browser sign-in, no key to manage
  or put ANTHROPIC_API_KEY in .env   # copy .env.example to .env first"""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="prompt-injection")
    parser.add_argument("--defense", action="append", default=[], choices=sorted(DEFENSES))
    parser.add_argument("--attack", action="append", default=[],
                        choices=[a.id for a in ATTACKS])
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--matrix", action="store_true")
    parser.add_argument("--model", default=None,
                        help="profile in models.toml, or provider:model (default: its default)")
    args = parser.parse_args(argv)

    load_env()
    try:
        profile = resolve(args.model)
        if profile.provider == "anthropic" and not has_credentials():
            print(NO_CREDENTIALS)
            return 1
        model = make_model(args.model)
    except (ConfigError, MissingSecret) as error:
        print(f"Can't use that model: {error}")
        return 1
    print(f"Model: {profile.name} = {profile.label}")
    attacks = [a for a in ATTACKS if not args.attack or a.id in args.attack]
    try:
        if args.matrix:
            print("\n" + matrix(model, attacks, args.repeat))
        else:
            hits = run(model, attacks, args.defense, args.repeat, show=args.show)
            print("\n" + score_line(hits, args.repeat))
    except anthropic.AuthenticationError:
        print("The API rejected the credentials. Check the key in .env (it is not printed here).")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
