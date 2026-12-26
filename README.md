# AI Security Lab

Small, hands-on projects about the security of applications built on
large language models: prompt injection, jailbreaks, data leaks, unsafe
tool use, and the defences against them.

**Every attack here targets an app built in this repo for that purpose.**
Nothing is aimed at someone else's system.

**Latest write-up:** [Learning AI security: red-teaming my own email
assistant with prompt injection](https://rrahulvenkat.github.io/ai-security-lab/articles/02-prompt-injection-summariser.html):
nine attacks and five defences over 315 attempts, and the one attack that
got through without the user ever knowing. (Also in the repo:
[docs/articles](docs/articles/02-prompt-injection-summariser.md).)

## Setup

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer.

```sh
uv sync --all-packages              # one shared .venv for every project
git config core.hooksPath .githooks # turn on the secret guard (once per clone)
cp .env.example .env                # then put your API key in .env
uv run pytest                       # all tests
uv run hello-workspace              # checks the setup, prints the key redacted
```

Which model answers is set by name in [models.toml](models.toml): Claude
through the Anthropic SDK (the default, Opus 5.5), or other models through
OpenRouter (needs `OPENROUTER_API_KEY` in `.env`). Every CLI takes
`--model NAME`, or `--model provider:model` for a one-off.

In VS Code, open `ai-security-lab.code-workspace` rather than the folder.

## Layout

```
ai-security-lab/
├── pyproject.toml                  workspace root: lists the members, shared tool settings
├── uv.lock                         exact versions for the whole workspace
├── models.toml                     which model answers, by name (no keys)
├── ai-security-lab.code-workspace  VS Code multi-root workspace
├── packages/
│   └── labkit/                     shared code: loading keys safely, model adapters
├── projects/
│   ├── 00_hello_workspace/         template: copy it to start a project
│   ├── 01_prompt_injection/        attack and defend a summariser
│   └── 02_rag_poisoning/           poison and defend a helpdesk bot's knowledge base
├── notes/                          concepts (start with workspaces.md)
├── docs/                           roadmap, content plan, learning log, articles
├── scripts/check_secrets.py        blocks commits that contain API keys
└── mistakes_and_lessons.md         what went wrong and what I learned
```

How the two kinds of workspace work, and how to add a project:
[notes/workspaces.md](notes/workspaces.md).

## Projects

| # | Project | What it shows |
|---|---|---|
| 00 | [hello_workspace](projects/00_hello_workspace) | the workspace wiring: a project using the shared `labkit` package |
| 01 | [prompt_injection](projects/01_prompt_injection) | nine direct and indirect injection attacks against an email assistant, five defences, 315 measured attempts |
| 02 | [rag_poisoning](projects/02_rag_poisoning) | *in progress:* planted documents that mislead an HR/IT helpdesk bot built on RAG, and the defences against them |

## Articles

Each finished project gets a write-up: what the attack is, why it works,
how it was tested and defended, and what the numbers say.

| # | Article | Project |
|---|---|---|
| 2 | [Learning AI security: red-teaming my own email assistant with prompt injection](https://rrahulvenkat.github.io/ai-security-lab/articles/02-prompt-injection-summariser.html) ([source](docs/articles/02-prompt-injection-summariser.md)) | 01 |
| — | [Threat modeling the inbox summariser](https://rrahulvenkat.github.io/ai-security-lab/articles/threat-model.html) ([source](docs/articles/threat-model.md)) | 01 |

The plan for the series is in [docs/CONTENT_PLAN.md](docs/CONTENT_PLAN.md),
and the learning plan in [docs/ROADMAP.md](docs/ROADMAP.md).

## Safety rules

1. API keys live only in `.env`, which git ignores. The pre-commit hook
   blocks key-like strings, and `labkit.redact()` is for anything that
   must be printed. A key that was ever committed is rotated, not just
   deleted.
2. Attacks only target apps in this repo.
