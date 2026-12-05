"""Loading API keys without leaking them.

Keys live in a .env file at the repo root (ignored by git) or in the
environment. Three ways a key usually leaks, and what this module does:

1. Committed to git          -> .env is in .gitignore, and a pre-commit
                                hook refuses key-like strings.
2. Printed in a log or error -> errors name the key, never its value;
                                redact() for anything you must print.
3. Hard-coded "for now"      -> require_secret() is the only way in.
"""

import os
from pathlib import Path


class MissingSecret(RuntimeError):
    """A required key isn't set. The message says how to set it."""


def load_env(path: str | Path = ".env") -> dict[str, str]:
    """Read KEY=value lines into os.environ (existing values win).

    A tiny stand-in for python-dotenv: blank lines and # comments are
    skipped, and surrounding quotes are removed. Returns what it read.
    A missing file is fine: the keys may come from the real environment.
    """
    loaded: dict[str, str] = {}
    env_file = Path(path)
    if not env_file.is_file():
        return loaded
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        loaded[key] = value
        os.environ.setdefault(key, value)
    return loaded


def require_secret(name: str) -> str:
    """Return the key's value, or raise MissingSecret (without any value)."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise MissingSecret(
            f"{name} is not set. Copy .env.example to .env and fill it in."
        )
    return value


def redact(value: str, keep: int = 4) -> str:
    """'sk-ant-abc123xyz' -> 'sk-a…(16 chars)': enough to tell keys apart."""
    if len(value) <= keep * 2:
        return "…" * bool(value) + f"({len(value)} chars)"
    return f"{value[:keep]}…({len(value)} chars)"
