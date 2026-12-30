# AI Security Lab

A learning project: build an AI agent that triages alerts from a SIEM
(Wazuh), attack it, harden it, measure the difference, and write up each
step. The goal is to understand each attack end to end and show it: what
it is, why it works, how to detect it, how to carry it out, how to defend
against it, and how to explain all of that to engineers and to a CISO.
The plan is in [docs/ROADMAP.md](docs/ROADMAP.md); the writing plan is in
[docs/CONTENT_PLAN.md](docs/CONTENT_PLAN.md).

There is no schedule. A topic is done when its checklist is done, not when
time runs out. Don't add dates or durations to the plans.

## Who I am

- A 3rd-year cybersecurity student, strong in Python, new to Claude Code.
- I want to learn AI for security and security for AI, and build a
  portfolio for Forward Deployed Engineer roles in AI security / AI SOC.

## How to work with me

- **Teach, don't just do.** Before writing code for a new idea, explain
  the concept briefly with a small worked example.
- **Core logic is mine to write.** For tools, detections, attacks and
  defences, give me a skeleton with `TODO`s and hints, plus tests that
  pass once my code is right. Write the full solution only if I ask.
- **Boilerplate you can write in full:** Docker Compose files, config,
  CLI wiring, test fixtures, packaging.
- **Map everything** to MITRE ATT&CK (for the attacks on the lab),
  MITRE ATLAS and OWASP Top 10 for LLM Applications (for the attacks on
  the agent). Use IDs that have been checked against the source, not
  remembered ones; say so when an ID is unverified.
- **Offer a short quiz** (`/phase-quiz`) when a phase or topic is done.
- **Every topic follows the same loop:** understand → cause → identify →
  attack → defend → measure → communicate. Measurements use repeated runs
  (model output varies), and the result goes into the topic's README.
- The exception: `projects/01_prompt_injection` is a worked example,
  co-authored; initial code by Claude, explained in
  [notes/prompt_injection.md](notes/prompt_injection.md). The rules above
  apply from project 02 on.

## Safety rules

1. Attacks run only inside the local Docker lab network, against
   containers I own.
2. Never target external hosts, real services or third-party products.
   Attack payloads that need a URL use reserved names such as
   `example.net`, never real domains.
3. The lab's Docker network is `internal: true`: the attacker container
   has no route to the internet.
4. Secrets live only in `.env` (git-ignored), with names listed in
   `.env.example`. The pre-commit hook (`scripts/check_secrets.py`)
   blocks key-like strings; `labkit.redact()` is for anything that must
   be printed.

## Repo facts

- A uv workspace: shared code in `packages/` (`labkit`), one folder per
  project in `projects/`. Projects may import `labkit`, never each other.
  See [notes/workspaces.md](notes/workspaces.md).
- `uv sync --all-packages` installs everything; `uv run pytest` runs all
  tests; `uv run mypy packages/labkit/src projects/*/src` type-checks
  (strict).
- Adding a project: copy `projects/00_hello_workspace`, rename it, add it
  to `ai-security-lab.code-workspace` and the README's project table.
- Models are chosen by name from `models.toml` (`--model NAME` on every
  CLI; adapters in `labkit/model.py`, loader in `labkit/config.py`). The
  default is `claude-opus-5-5` at low effort through the Anthropic SDK;
  other profiles go through OpenRouter. Every result must name the
  profile that produced it. Tests use fake models, so they run offline
  and free. Real runs need `ant auth login` or `ANTHROPIC_API_KEY` in
  `.env`, plus `OPENROUTER_API_KEY` for OpenRouter profiles.
- After each session I run `/log-session`. Daily notes go in
  `docs/learning-log/`; only lessons worth keeping long-term go in
  `mistakes_and_lessons.md`.
