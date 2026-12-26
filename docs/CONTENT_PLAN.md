# Content plan: "Attack My AI Agent"

The articles are the proof: each one shows I understood a problem, fixed
it, and can explain what I did. No publishing schedule: an article is
published when its topic is done (see [ROADMAP.md](ROADMAP.md)).

## Channels

| Channel | Role | Per finished topic |
|---|---|---|
| GitHub | the hub: code, READMEs, roadmap, links to every article | README results updated |
| Medium | technical deep dives | one article |
| LinkedIn | reach: recruiters and AI security people | one short post: the problem, the key number, the link |

**Later: Substack.** A newsletter needs a regular rhythm, which this plan
doesn't have. Start it once a few articles are out, with a round-up of
them as the first issue.

## Article template

1. **Threat:** what the attack is, in one paragraph
2. **Why it matters:** who gets hurt, and how
3. **Root cause:** why it works (the part that shows understanding)
4. **Lab setup:** what was built, with a diagram if it helps
5. **Simulate:** the attack, step by step
6. **Detect:** how to tell it happened, and how success was judged
7. **Defend:** what was changed, and why
8. **Measure:** success rate before and after, from repeated runs
9. **CISO summary:** 3 lines: the risk, what reduced it, what's left
10. **Repo link**

Every article names its MITRE ATT&CK / ATLAS and OWASP IDs.

`/draft-article` turns a topic's learning-log entries and code into an
outline with questions. I write the article in my own voice.

## Articles

| # | Article | From | Status |
|---|---|---|---|
| 1 | Intro: why I'm attacking my own AI agent | — | [ ] |
| 2 | Prompt injection, explained with a vulnerable summariser | Project 01 | [ ] |
| 3 | RAG poisoning: one document that misleads every employee | Project 02 | [ ] |
| 4 | Building a Wazuh lab with Docker | Project 03 Phase 0 | [ ] |
| 5 | SSH brute force: simulate, detect, explain | Project 03 Phase 0 | [ ] |
| 6 | From alerts to AI verdicts | Project 03 Phase 1 | [ ] |
| 7 | Anomaly scores with Isolation Forest | Project 03 Phase 1 | [ ] |
| 8 | Prompt injection through log fields | Project 03 Phase 2 | [ ] |
| 9 | Excessive agency: when the agent does too much | Project 03 Phase 2 | [ ] |
| 10 | Data exfiltration through URLs | Project 03 Phase 2 | [ ] |
| 11 | System-prompt leakage | Project 03 Phase 2 | [ ] |
| 12 | Automated red teaming with garak and promptfoo | Project 03 Phase 2 | [ ] |
| 13 | Hardening, with numbers | Project 03 Phase 3 | [ ] |
| 14 | Shipping like a Forward Deployed Engineer | Project 03 Phase 4 | [ ] |
| 15 | Wrap-up: what the metrics say | all | [ ] |

Article 2 can stand alone, or be folded into the intro. Decide when the
outline exists.
