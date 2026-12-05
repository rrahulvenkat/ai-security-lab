"""Check the workspace is wired up: `uv run hello-workspace`."""

import sys

from labkit import MissingSecret, load_env, redact, require_secret

KEY_NAME = "ANTHROPIC_API_KEY"


def main() -> int:
    load_env()
    print("labkit imported from:", sys.modules["labkit"].__file__)
    try:
        key = require_secret(KEY_NAME)
    except MissingSecret as error:
        print(f"Not ready for model calls yet: {error}")
        return 1
    print(f"{KEY_NAME} found: {redact(key)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
