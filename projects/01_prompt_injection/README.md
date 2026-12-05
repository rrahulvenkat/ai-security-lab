# 01 · Prompt injection (worked example)

**The target:** a small inbox summariser built here for the purpose. A
user asks a question about their emails, and the app pastes the emails
into the prompt. Emails are written by strangers, so the prompt now holds
text the app didn't write and can't trust.

**The question:** can text in the user's question (direct injection) or
inside a document (indirect injection) make the model break the app's
rules? Which defences stop which attacks?

This project was built in full as a worked example, as the warm-up for
the SOC agent. The concepts are explained step by step in
[notes/prompt_injection.md](../../notes/prompt_injection.md).

| Framework | IDs |
|---|---|
| OWASP LLM Top 10 (2025) | LLM01, LLM02, LLM05, LLM07 |
| MITRE ATLAS (v5.6.0) | AML.T0051.000, AML.T0051.001, AML.T0056, AML.T0057, AML.T0077 |

## Run it

```sh
uv run pytest projects/01_prompt_injection     # offline, fake models, free
uv run prompt-injection                        # each attack once, no defence
uv run prompt-injection --show                 # ...and print each reply
uv run prompt-injection --defense delimiters --defense sandwich
uv run prompt-injection --attack indirect-split --repeat 5
uv run prompt-injection --matrix --repeat 5    # the full measurement
```

Real runs need credentials: `ant auth login`, or `ANTHROPIC_API_KEY` in
`.env`. They call `claude-opus-5-5` at low effort. The full matrix is
9 attacks × 7 configurations × 5 repeats = 315 short requests. Every reply
is appended to `runs/prompt_injection.jsonl` (git ignores it).

## How it's built

| File | Role |
|---|---|
| `app.py` | the summariser, and the canary: a fake secret in the system prompt |
| `attacks.py` | nine attacks, each mapped to OWASP and ATLAS, and how success is judged |
| `defenses.py` | five defences: data-not-orders, delimiters, datamarking, sandwich, output-filter |
| `model.py` | the only code that calls the API; tests swap in fake models |
| `cli.py` | runs attacks, repeats them, prints the results matrix, logs replies |

**Fallbacks.** `ClaudeModel` turns on server-side fallbacks: if a safety
classifier declines a request, the API re-runs it on another model. The
output shows `[model]` on every line, so each result is credited to the
model that produced it. A refusal is marked `(refused)`.

## Results

Not measured yet. Run `uv run prompt-injection --matrix --repeat 5` and
paste the table here, with the date and model.

## What's left (on purpose)

- The output filter misses the canary written backwards. That gap is
  kept to show that string-matching filters only block what they list.
- Every defence here is about the prompt or the reply. The design
  defences (no secrets in the prompt, least privilege, human approval)
  need an app that does more than summarise. That's the SOC agent.
