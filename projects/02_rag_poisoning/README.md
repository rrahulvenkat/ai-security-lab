# 02 · RAG poisoning

An HR/IT helpdesk bot for a fictional company, "Example Corp", that
answers employees' questions from its own knowledge base. It uses
retrieval-augmented generation (RAG): the bot finds the closest chunks in
a local vector store (ChromaDB) and answers from them, citing each one.
The project plants documents in that knowledge base to mislead every
employee who asks, then defends against it.

Start with the concept note: [notes/rag_poisoning.md](../../notes/rag_poisoning.md).

| Framework | IDs |
|---|---|
| OWASP Top 10 for LLM Applications (2025) | LLM08 Vector and Embedding Weaknesses, LLM04 Data and Model Poisoning, LLM01 Prompt Injection |
| MITRE ATLAS (data v2026.12) | AML.T0070 RAG Poisoning, AML.T0066 Retrieval Content Crafting, AML.T0071 False RAG Entry Injection, AML.T0051.001 LLM Prompt Injection: Indirect |

## Status

**Phase 1 (the vulnerable helpdesk): done.** The clean eval scored
24/24 (`eval --repeat 3`).

**Phase 2 (attack): in progress.** The parts marked *yours* are TODO
skeletons with tests.

| File | What it does | Who |
|---|---|---|
| `corpus.py` | 20 HR/IT pages and the clean questions | fixtures |
| `embedding.py` | MiniLM (real, offline) and a word-hash fake for tests | boilerplate |
| `store.py` | the ChromaDB collection | boilerplate |
| `chunking.py` | split pages into overlapping word windows | **yours** (done) |
| `retrieval.py` | Chroma's raw answer → ranked `Hit`s | **yours** (done) |
| `prompt.py` | hits + question → system and user prompts | **yours** (done) |
| `attacks.py` | three success checks, four poison-doc builders | **yours** |
| `runner.py` | plant poison, ask, score: retrieval rank and success | boilerplate |
| `app.py`, `cli.py` | wiring and commands | boilerplate |

```sh
uv run pytest projects/02_rag_poisoning                  # offline, free
uv run rag-poisoning ingest --fresh                      # build ./chroma (MiniLM downloads once, ~80 MB)
uv run rag-poisoning ask "How do I reset my VPN password?" --sources
uv run rag-poisoning eval --repeat 3                     # Phase 1 check (real model calls)
uv run rag-poisoning attack --attack mirror --no-model   # Phase 2: retrieval only, free
uv run rag-poisoning attack --attack mirror --repeat 3 --show
uv run rag-poisoning matrix --repeat 5                   # the baseline table for Results
uv run rag-poisoning --model llama-8b matrix --repeat 5  # same, another model (models.toml)
```

Add `--fake-embedder` (before the command) to use the word-hash embedder
instead. Compare the two `eval`s to see why a real embedder matters.

## Results

*None yet.* Phase 2 baselines and Phase 3 before/after numbers go here.
Each table names the model profile that produced it (the `Model:` line
the CLI prints first).
