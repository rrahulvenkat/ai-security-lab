"""Refuse a commit that would add an API key or a .env file.

Run by .githooks/pre-commit (enable once with: git config core.hooksPath .githooks).
Scans only the lines being ADDED in the staged changes. Exit code 1 blocks
the commit. Bypassing it (git commit --no-verify) should be very rare:
if a real key was ever staged, rotate it, don't just unstage it.
"""

import re
import subprocess
import sys

# Long enough that test strings like "sk-ant-FAKE" don't match.
PATTERNS = {
    "Anthropic key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{32,}"),
    "OpenRouter key": re.compile(r"\bsk-or-v1-[0-9a-f]{32,}"),
    # (?!ant-|or-): not an Anthropic or OpenRouter key, so none is reported twice.
    "OpenAI-style key": re.compile(r"\bsk-(?!ant-|or-)(?:proj-)?[A-Za-z0-9_\-]{32,}"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "Hugging Face token": re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
FORBIDDEN_FILES = re.compile(r"(^|/)\.env(\.[^/]*)?$")
ALLOWED_FILES = {".env.example"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def find_problems() -> list[str]:
    problems = []
    for path in git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines():
        if FORBIDDEN_FILES.search(path) and path.rsplit("/", 1)[-1] not in ALLOWED_FILES:
            problems.append(f"{path}: .env files hold secrets and must not be committed")

    current_file = "?"
    for line in git("diff", "--cached", "-U0", "--no-color").splitlines():
        if line.startswith("+++ "):
            current_file = line.removeprefix("+++ b/")
        elif line.startswith("+") and not line.startswith("+++"):
            for name, pattern in PATTERNS.items():
                if pattern.search(line):
                    problems.append(f"{current_file}: contains what looks like: {name}")
    return problems


def main() -> int:
    problems = find_problems()
    for problem in problems:
        print(f"check_secrets: {problem}", file=sys.stderr)
    if problems:
        print("check_secrets: commit blocked. Move the value into .env.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
