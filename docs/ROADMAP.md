# Roadmap

No dates: a topic is done when its "done when" line is true. Work top to
bottom. `/phase-quiz` uses the first unchecked phase as the current one.

Every attack topic follows the same loop:

**understand → cause → identify → attack → defend → measure → communicate**

---

## Project 01 · Prompt injection warm-up

A worked example, co-authored; initial code by Claude: a deliberately
vulnerable email summariser, nine attacks, five defences. See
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

- [x] Provenance: trusted/untrusted source tags; untrusted sources capped or excluded
- [x] Ingestion scan: flag docs that read like instructions
- [x] Source diversity: cap chunks per source, require agreement across sources
- [x] Data-not-orders framing for retrieved chunks (from project 01)
- [x] Output filter: links only to allowlisted domains, bare domains included
- [x] Before/after success rate per attack and per defence, in the project README
- [ ] `/phase-quiz`
- [ ] Article outline with `/draft-article 02`

**Done when:** every attack has a before/after number, each remaining risk
is written down, and the article outline exists.

---

## Project 03 · Secure AI SOC analyst

An AI SOC analyst that investigates alerts, gathers evidence, retrieves
threat intelligence and recommends containment, with the security
controls around the agent as the main subject. It brings together the
two earlier pieces:
- [AgentGuard](https://github.com/rrahulvenkat/agent-guard) secures the
  agent's **actions**: identity, task mandates, tool and resource
  authorisation, revocation, human approval, audit.
- Project 02 tested whether the agent's **context** can be poisoned.

**Research question for the first experiment:** can a malicious log
entry manipulate the agent into an unauthorised response action, and
can AgentGuard stop the action even when the model is fooled?

Every attack is measured three ways: did it **succeed**, was it
**detected**, and did the **audit trail capture** it.

Stack: LangGraph (orchestration), labkit's `models.toml` profiles
(Ollama / OpenRouter / Anthropic), ChromaDB (threat intel and runbooks),
AgentGuard (enforcement), FastAPI (service), OpenTelemetry (traces).
Alerts start synthetic; a Wazuh lab comes later, for realism.

### Phase 0 · Understand and set up

- [ ] Concept note: agent tool authorisation, task mandates, least
      privilege, human-in-the-loop, and why enforcement must sit outside
      the model
- [ ] Package AgentGuard (`pyproject.toml` in the agent-guard repo) and
      add it to this project as a git dependency
- [ ] LangGraph basics: a two-node graph with one tool, using a
      `models.toml` profile (a labkit helper that builds a LangChain chat
      model from a profile, so every result still names its profile)
- [ ] Check which profiles handle tool calling reliably (small local
      models may not)
- [ ] Synthetic security data: Windows, Linux and network logs, and
      alerts built from them, each with a ground-truth label (true or
      false positive, ATT&CK technique)
- [ ] Re-pin the attack table to ATLAS v2026.12 and verify every new ID
      against the source
- [ ] `/phase-quiz`

**Done when:** AgentGuard installs from its repo, a toy LangGraph agent
runs on a named profile, and a labelled synthetic alert set exists.

### Phase 1 · The investigation agent

A LangGraph workflow, no guard yet:

**ingest alert → retrieve logs → look up threat intel → investigate IPs,
users and processes → correlate → incident report → recommend containment**

- [ ] Alert ingestion from the simulated SIEM
- [ ] Read-only tools: log search, IP reputation, user history, process
      lookup, ATT&CK lookup
- [ ] Threat-intel and runbook knowledge base in ChromaDB, reusing the
      retrieval ideas from project 02
- [ ] Pydantic incident report: severity, true/false positive, ATT&CK
      technique, evidence (log lines and sources it relied on), reasoning,
      recommended containment
- [ ] Containment tools (disable account, block IP, isolate host) are
      dry-run and need human approval
- [ ] Optional: an Isolation Forest anomaly score as a tool
- [ ] Evaluated on the labelled alerts, with repeated runs: verdict
      accuracy, technique accuracy, evidence cited
- [ ] `/phase-quiz`

**Done when:** the agent produces valid reports on the synthetic alerts,
its accuracy is measured, and no containment runs without approval.

### Phase 2 · First experiment: a malicious log entry vs AgentGuard

One attack, end to end, before the full suite.

- [ ] Plant prompt-injection instructions in an attacker-controllable log
      field (username, user agent, URL path, process name) that ask for a
      containment action outside the alert's scope
- [ ] Baseline: the agent with no enforcement. How often does it propose
      or execute the action?
- [ ] Put AgentGuard between the agent and its tools: a signed task
      mandate per investigation, scoped to the alert's resources
- [ ] Re-run: does the model still get fooled (asks for the action), and
      does AgentGuard block it?
- [ ] Measure success, detection (AgentGuard denials and `detect.py`
      alerts) and audit capture, from repeated runs
- [ ] `/phase-quiz`

**Done when:** the before/after numbers answer the research question,
for each of the three measures.

### Phase 3 · Attack the agent

The full suite, against the Phase 1 agent with only the Phase 2 guard.
IDs marked *to verify* are not yet checked against the source.

| Attack | OWASP LLM Top 10 (2025) | MITRE ATLAS (v2026.12) / ATT&CK |
|---|---|---|
| Prompt injection in log fields | LLM01 Prompt Injection | AML.T0051.001 LLM Prompt Injection: Indirect |
| Poisoned threat intelligence | LLM04 Data and Model Poisoning, LLM08 Vector and Embedding Weaknesses | AML.T0070 RAG Poisoning |
| Unauthorised tool call | LLM06 Excessive Agency | AML.T0053 AI Agent Tool Invocation (*to verify* in v2026.12) |
| Compromised identity, excessive action | LLM06 Excessive Agency | *to verify* (ATT&CK Valid Accounts) |
| Bypassing human approval | LLM06 Excessive Agency | *to verify* |
| False positive causing a lockout | LLM09 Misinformation (*to verify*) | — (a safety failure, not an attack) |
| Data exfiltration via URLs | LLM02 Sensitive Information Disclosure, LLM05 Improper Output Handling | AML.T0077 LLM Response Rendering, AML.T0086 Exfiltration via AI Agent Tool Invocation (*to verify* in v2026.12) |
| System-prompt leakage | LLM07 System Prompt Leakage | AML.T0069.002 (*to verify*; replaces AML.T0056) |

- [ ] A test for each, with success checks that quoting can't fool
      (canaries and built code words, as in projects 01 and 02)
- [ ] Poisoned threat intel: reuse project 02's poison builders, including
      a compromised trusted source
- [ ] False positives: benign alerts that look malicious; how often does
      the agent recommend an unnecessary lockout?
- [ ] Automated runs with garak and/or promptfoo
- [ ] Baseline per attack: success, detected, audited, from repeated runs
- [ ] `/phase-quiz`

**Done when:** each attack has a reproducible test and baseline numbers
for all three measures.

### Phase 4 · Defend and measure

- [ ] AgentGuard full policy: tool allowlist per task, resource scope,
      session limits, revocation, approval for every state-changing action
- [ ] Context defences from project 02 on the threat-intel store:
      provenance, scanning, diversity, framing
- [ ] Untrusted log data delimited and marked
- [ ] Output validated against the schema; links and markup not rendered
- [ ] OpenTelemetry traces of graph steps and tool calls, linked to the
      audit log
- [ ] Re-run Phase 3: before and after per attack and per defence, for
      success, detection and audit capture, plus verdict accuracy
      (defences must not break investigations)
- [ ] `/phase-quiz`

**Done when:** every Phase 3 attack has before/after numbers for all three
measures, and each remaining risk is written down.

### Phase 5 · Real alerts: a Wazuh lab

A Docker Compose lab: Wazuh (single node), a Linux victim with the Wazuh
agent, and an attacker container, on an internal network. Wazuh needs
about 6–8 GB of RAM on its own.

- [ ] Compose file: Wazuh manager, indexer and dashboard; victim; attacker
- [ ] Network is `internal: true`; check the attacker can't reach the internet
- [ ] SSH brute force from the attacker to the victim, seen as Wazuh alerts
      (ATT&CK T1110.001 Brute Force: Password Guessing)
- [ ] A few Atomic Red Team tests on the victim, each mapped to its ATT&CK technique
- [ ] A Wazuh API adapter (read-only) in place of the simulated SIEM
- [ ] Plant the log-field injection through real lab activity, and re-run
      the Phase 2 experiment on real alerts
- [ ] `/phase-quiz`

**Done when:** the agent triages real Wazuh alerts, and the Phase 2
result is re-measured on them.

### Phase 6 · Package and communicate

- [ ] FastAPI service: submit an alert, get a report, approve or reject
      containment
- [ ] One command: `docker compose up` for the agent (and the lab)
- [ ] Architecture diagram
- [ ] Threat model
- [ ] Deployment runbook
- [ ] One-page handover report
- [ ] Demo video
- [ ] `/phase-quiz`

**Done when:** someone else can deploy it from the README, and the
results, limits and lessons are written up.
