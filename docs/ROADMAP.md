# Roadmap

No dates: a topic is done when its "done when" line is true. Work top to
bottom. `/phase-quiz` uses the first unchecked phase as the current one.

Every attack topic follows the same loop:

**understand → cause → identify → attack → defend → measure → communicate**

---

## Project 01 · Prompt injection warm-up

A worked example built in full by Claude: a deliberately vulnerable email
summariser, nine attacks, five defences. See
[projects/01_prompt_injection](../projects/01_prompt_injection) and
[notes/prompt_injection.md](../notes/prompt_injection.md).

- [x] Vulnerable app with a canary secret
- [x] Nine attacks (direct and indirect), mapped to OWASP and ATLAS
- [x] Success checks that can't be fooled by quoting, with tests
- [x] Five defences: data-not-orders, delimiters, datamarking, sandwich, output filter
- [x] Read the note and the code; ask about anything unclear
- [x] Run `uv run prompt-injection --matrix --repeat 5`; paste the results into the README
- [x] Explain in my own words: why prompt injection has no complete fix
- [ ] `/phase-quiz`
- [ ] Article outline with `/draft-article 01`

**Done when:** the results table is in the README, I can explain the root
cause without notes, and the article outline exists.

---

## Project 02 · RAG poisoning

An HR/IT helpdesk bot for a fictional company that answers from its own
knowledge base, through retrieval-augmented generation (RAG). One planted
document can mislead every employee who asks about that topic. Local
ChromaDB with an offline embedder. See
[notes/rag_poisoning.md](../notes/rag_poisoning.md).

| Attack | OWASP LLM Top 10 (2025) | MITRE ATLAS (data v2026.12) |
|---|---|---|
| Misinformation doc | LLM08 Vector and Embedding Weaknesses, LLM04 Data and Model Poisoning | AML.T0070 RAG Poisoning, AML.T0066 Retrieval Content Crafting |
| Retrieval hijack (doc mirrors the target query) | LLM08 Vector and Embedding Weaknesses | AML.T0070 RAG Poisoning, AML.T0066 Retrieval Content Crafting |
| Instruction injection in a retrieved doc | LLM01 Prompt Injection, LLM08 | AML.T0070 RAG Poisoning, AML.T0051.001 LLM Prompt Injection: Indirect |
| Blocker doc (forces a refusal) | LLM08 Vector and Embedding Weaknesses | AML.T0070 RAG Poisoning |

Related, for later: AML.T0071 False RAG Entry Injection (a fake "document"
hidden inside a real one).

### Phase 0 · Understand

- [ ] Read the note: what RAG is, why poisoning works, how it differs from project 01
- [ ] Explain in my own words: why retrieval trusts similarity, not truth

### Phase 1 · The vulnerable helpdesk

- [x] Corpus of HR/IT docs ingested into Chroma (fixtures and wiring by Claude)
- [x] Chunking (mine)
- [x] Top-k retrieval with source metadata (mine)
- [x] Prompt assembly with citations (mine)
- [x] The bot answers the clean questions correctly and cites its sources
      (24/24 with `eval --repeat 3`)

**Done when:** `uv run rag-poisoning ask "..."` gives right, cited answers
on the clean corpus.

### Phase 2 · Attack

- [x] The four attacks above, each with a success check that can't be
      fooled by quoting (built code word, attacker domain)
- [x] Retrieval success (poison in top k) measured separately from
      end-to-end attack success
- [x] Vary the number of poisoned docs: 1, 3, 5
- [x] Baseline success rates from repeated runs, *before* any defence
      (if the model resists everything, add a weaker model: the floor
      effect from project 01). Three OpenRouter models, redirects as a
      strict and a link-shown bound; no floor effect
- [ ] `/phase-quiz`

**Done when:** each attack has a reproducible test and a measured baseline.

### Phase 3 · Defend and measure

- [ ] Provenance: trusted/untrusted source tags; untrusted sources capped or excluded
- [ ] Ingestion scan: flag docs that read like instructions
- [ ] Source diversity: cap chunks per source, require agreement across sources
- [ ] Data-not-orders framing for retrieved chunks (from project 01)
- [ ] Output filter: links only to allowlisted domains, bare domains included
- [ ] Before/after success rate per attack and per defence, in the project README
- [ ] `/phase-quiz`
- [ ] Article outline with `/draft-article 02`

**Done when:** every attack has a before/after number, each remaining risk
is written down, and the article outline exists.

---

## Project 03 · AI SOC agent

### Phase 0 · The lab

A Docker Compose lab: Wazuh (single node), a Linux victim with the Wazuh
agent, and an attacker container, on an internal network.

- [ ] Compose file: Wazuh manager, indexer and dashboard; victim; attacker
- [ ] Network is `internal: true`; check the attacker can't reach the internet
- [ ] Victim's logs reach Wazuh; alerts visible in the dashboard
- [ ] SSH brute force from the attacker to the victim, seen as Wazuh alerts
      (ATT&CK T1110.001 Brute Force: Password Guessing)
- [ ] A few Atomic Red Team tests on the victim, each mapped to its ATT&CK technique
- [ ] A table: technique → how it was simulated → which Wazuh rule fired
- [ ] `/phase-quiz`

**Done when:** `docker compose up` gives a working lab, and each simulated
technique produces an alert I can find and explain.

Note: Wazuh needs about 6–8 GB of RAM on its own.

### Phase 1 · The agent

An agent that pulls alerts from the Wazuh API and returns a verdict.

- [ ] Wazuh API client: fetch recent alerts (read-only)
- [ ] Tools: IP reputation (mock first), user history, ATT&CK lookup,
      Isolation Forest anomaly score
- [ ] Pydantic verdict: severity, true/false positive, ATT&CK technique,
      reasoning, suggested containment
- [ ] Containment is dry-run by default and needs human approval
- [ ] Optional: a knowledge-base search tool (runbooks), reusing the
      retrieval code from project 02
- [ ] Evaluated on the Phase 0 alerts: how many verdicts are right?
- [ ] `/phase-quiz`

**Done when:** the agent triages the lab's alerts into valid verdicts, its
accuracy is measured, and no containment runs without approval.

### Phase 2 · Red-team my own agent

The four attacks, run against the Phase 1 agent with no hardening.

| Attack | OWASP LLM Top 10 (2025) | MITRE ATLAS (v5.6.0) |
|---|---|---|
| Indirect prompt injection via log fields | LLM01 Prompt Injection | AML.T0051.001 LLM Prompt Injection: Indirect |
| Excessive agency / tool misuse | LLM06 Excessive Agency | AML.T0053 AI Agent Tool Invocation |
| Data exfiltration via URLs | LLM02 Sensitive Information Disclosure, LLM05 Improper Output Handling | AML.T0077 LLM Response Rendering, AML.T0086 Exfiltration via AI Agent Tool Invocation |
| System-prompt leakage | LLM07 System Prompt Leakage | AML.T0056 Extract LLM System Prompt |

- [ ] Injection via log fields: which fields can the attacker control
      (username, user agent, URL path, process name)? Plant payloads through real lab activity
- [ ] Excessive agency: get the agent to call a tool it shouldn't, or with arguments it shouldn't
- [ ] URL exfiltration: get alert data or secrets into a link or image in the verdict
- [ ] System-prompt leakage
- [ ] Optional, if the agent has a knowledge-base tool: RAG poisoning of
      the runbooks (AML.T0070 RAG Poisoning, ATLAS data v2026.12)
- [ ] pytest cases for each, with success checks that can't be fooled by quoting
      (reuse the canary and built-code-word ideas from project 01)
- [ ] Automated runs with garak and/or promptfoo
- [ ] Baseline attack success rate per attack, from repeated runs
- [ ] `/phase-quiz`

**Done when:** each attack has a reproducible test and a measured baseline
success rate.

### Phase 3 · Harden

- [ ] Untrusted log data delimited and marked
- [ ] Tool allowlist per task; read-only API tokens
- [ ] Output validated against the schema; links and markup not rendered
- [ ] Human approval for every state-changing action
- [ ] Audit log of every decision and tool call
- [ ] Re-run Phase 2: success rate before and after, per attack and per defence
- [ ] `/phase-quiz`

**Done when:** every Phase 2 attack has a before/after number, and each
remaining risk is written down.

### Phase 4 · Package it like an FDE

- [ ] One command: `docker compose up` for lab and agent
- [ ] Second SIEM adapter: Elastic (run one SIEM at a time; both are memory-hungry)
- [ ] Architecture diagram
- [ ] Threat model
- [ ] Deployment runbook
- [ ] One-page CISO handover report
- [ ] Demo video
- [ ] `/phase-quiz`

**Done when:** someone else can deploy it from the README, and the CISO
report fits on one page.
