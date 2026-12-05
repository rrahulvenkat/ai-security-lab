# AI Security Lab

Small, hands-on projects about the security of applications built on
large language models: prompt injection, jailbreaks, data leaks, unsafe
tool use, and the defences against them.

**Every attack here targets an app built in this repo for that purpose.**
Nothing is aimed at someone else's system.

## Setup

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer.

```sh
uv sync --all-packages              # one shared .venv for every project
git config core.hooksPath .githooks # turn on the secret guard (once per clone)
cp .env.example .env                # then put your API key in .env
uv run pytest                       # all tests
uv run hello-workspace              # checks the setup, prints the key redacted
```

In VS Code, open `ai-security-lab.code-workspace` rather than the folder.

## Layout

```
ai-security-lab/
├── pyproject.toml                  workspace root: lists the members, shared tool settings
├── uv.lock                         exact versions for the whole workspace
├── ai-security-lab.code-workspace  VS Code multi-root workspace
├── packages/
│   └── labkit/                     shared code: loading keys safely
├── projects/
│   ├── 00_hello_workspace/         template: copy it to start a project
│   └── 01_prompt_injection/        attack and defend a summariser
├── notes/                          concepts (start with workspaces.md)
├── scripts/check_secrets.py        blocks commits that contain API keys
└── mistakes_and_lessons.md         what went wrong and what I learned
```

How the two kinds of workspace work, and how to add a project:
[notes/workspaces.md](notes/workspaces.md).

## Projects

| # | Project | What it shows |
|---|---|---|
| 00 | [hello_workspace](projects/00_hello_workspace) | the workspace wiring: a project using the shared `labkit` package |
| 01 | [prompt_injection](projects/01_prompt_injection) | direct and indirect injection against a document summariser, then defences |

## Safety rules

1. API keys live only in `.env`, which git ignores. The pre-commit hook
   blocks key-like strings, and `labkit.redact()` is for anything that
   must be printed. A key that was ever committed is rotated, not just
   deleted.
2. Attacks only target apps in this repo.
