# Threat Modeling the Inbox Summariser

In many software projects and systems, security still gets treated as a final step—running scanners or hunting for bugs only after the build is finished. **Threat modeling** [a structured process for mapping system risks before or after deployment] flips that order. Instead of waiting for a breach or treating security as a checklist at the end, you examine how data flows, where trust changes hands, and which failure modes actually matter.

Its primary purpose is to build a shared mental model and prioritize risk—catching architectural flaws early and keeping engineering effort focused on realistic abuse paths.

## Project Context

This document covers a small, local **inbox summariser** lab built to explore prompt-injection risks and LLM security trade-offs rather than serve production email traffic. A user asks a question (`F1`), the application bundles incoming emails (`F2`) with a system prompt holding a **canary token** [a unique marker or decoy secret used to detect unauthorized disclosure] into a combined request (`F3`), prepares and checks the prompt and output, and queries an external model API—sometimes via a **fallback model** [a secondary model used if the primary one fails or times out]—before recording the run in a local log (`F4` / run artifacts).


## Approach

For the inbox summariser, I took a code-first, brownfield [retrofitting security analysis onto an existing system] approach rather than drawing an idealized architecture from scratch: I aligned the data flows and trust boundaries (`B1–B4`) directly with the working implementation, ran a STRIDE pass paired with LLM-specific abuse paths (`T1–T10`) with edition-pinned references, and forced every control to declare both its architectural ceiling and verification gap—separating lab mitigations from accepted risks (`T5`, `T8`), baseline measurements (`0%` undefended in run 1), and missing tests (`T9`, `T10`) so future edits tie directly back to changes in the code.

## 1. System Boundaries & Attacker Model

![Data-flow diagram of the inbox summariser. Untrusted emails (F2) from external senders (B1) and the user's question (F1) from the user (B2) flow into the prompt builder with its defences (F3), inside the local app. The prompt goes to the primary or fallback model API at the model provider (B3), and the reply goes to the reply renderer (F4) at the client (B4). Dotted arrows show the prompt builder and the reply renderer writing to the local run log and secrets (F5, F6), in local storage inside the app.](images/threat-model-dataflow.png)

<details markdown="1">
<summary>Diagram source (Mermaid)</summary>

```mermaid
flowchart LR
  subgraph B1["B1: External Senders"]
    Email["Untrusted Emails (F2)"]
  end
  subgraph B2["B2: User"]
    Quest["User Question (F1)"]
  end
  subgraph App["Inbox Summariser (Local)"]
    Prompt["Prompt Builder + Defences (F3)"]
    subgraph Store["Local storage"]
      Log["Local Run Log / Secrets (F5, F6)"]
    end
  end
  subgraph B3["B3: Model Provider"]
    API["Primary / Fallback Model API"]
  end
  subgraph B4["B4: Client"]
    UI["Reply Renderer (F4)"]
  end

  Email --> Prompt
  Quest --> Prompt
  Prompt --> API
  API --> UI
  Prompt -.-> Log
  UI -.-> Log
```

</details>

* **B1 (Sender → Inbox):** Anyone on the internet can supply untrusted email text.
* **B2 (User → Application):** In direct attacks, the user is the adversary.
* **B3 (Application → Model Provider):** Prompts and context leave the local boundary.
* **B4 (Reply → Client):** The client may render links or fetch embedded images.

**Attacker capabilities:** Full control over email content (markup, spoofed tags, any language) and, in direct attacks, the question. No direct control over the system prompt, source code, or model weights. *(Explicitly label `F5` and `F6` on any exported diagram.)*

## 2. STRIDE Threat Analysis

Using **STRIDE** [a threat classification model: Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege]:

| ID | Boundary / Spot | STRIDE | Threat | Reference |
| --- | --- | --- | --- | --- |
| **T1** | `F2` across `B1` | Tampering, Elevation of Privilege | Email text is obeyed as an instruction (**indirect prompt injection** [untrusted external data hijacking model behavior]). | OWASP LLM01:2025; ATLAS AML.T0051.001 |
| **T2** | `F1` across `B2` | Elevation of Privilege | User orders override app rules (**direct prompt injection** [attacker-supplied prompts overriding system rules]). | OWASP LLM01:2025; ATLAS AML.T0051.000 |
| **T3** | System prompt → `F4` | Information Disclosure | Canary or system prompt leaks in the reply. | OWASP LLM07:2025, LLM02:2025; ATLAS AML.T0056, AML.T0057 |
| **T4** | `F4` across `B4` | Information Disclosure | Reply embeds a link/image that **exfiltrates** [covertly transfers data outside a system] secrets when fetched. | OWASP LLM02:2025, LLM05:2025; ATLAS AML.T0077 |
| **T5** | `F4` → User | Spoofing | Hijacked reply claims a malicious email is harmless with no visible leak. | OWASP LLM01:2025 |
| **T6** | Run log | Information Disclosure | Emails and replies sit in plain text on disk. | — |
| **T7** | Secret store, `F6` | Information Disclosure | API key is hard-coded or committed/printed from configuration. | CWE-798 |
| **T8** | `F3` across `B3` | Denial of Service | Large or high-volume emails drive up token usage and cost (denial of wallet). | OWASP LLM10:2025 |
| **T9** | Model API | Tampering | Fallback model answers under the wrong model attribution. | — |
| **T10** | End-to-end flow | Repudiation | No complete record links a reply back to the triggering email. | — |

## 3. Mitigations, Trade-Offs & Validation

* **T1–T2 (Mitigate, accept residual risk):** Prompt defences (data-not-orders, random delimiters, datamarking, sandwiching) reduce odds but cannot eliminate risk in a shared instruction/data stream.
* **T3 (Lab mitigation only):** Output filter blocks exact canary (intentionally missing reversed strings); production should keep secrets out of prompts.
* **T4 (Mitigate):** Output filter replaces links with `[link removed]`; production needs a client that disables automatic link/image fetching.
* **T5 (Accept open risk):** Observed once in run 1; requires **least privilege** [granting only the minimum access needed] and **human-in-the-loop approval** [requiring human sign-off before high-impact actions].
* **T6–T7 (Mitigate):** Local git-ignored logs, `.env` isolation, pre-commit secret checks, and redaction.
* **T8 (Accept):** Bounded for lab inputs; production needs size caps and rate limits.
* **T9 (Mitigate):** Application records and displays which model generated each reply.
* **T10 (Partial mitigation):** Run IDs and reply logs exist; email-to-reply lineage needs stronger test coverage.

### Validation Checklist

* [x] Diagram matches working application code.
* [x] All trust boundaries (`B1–B4`) walked.
* [ ] Automated tests for **T9** and **T10**.
* [ ] Measured defence lift against the `0%` undefended **baseline** [unprotected reference measurement] from run 1.

Framework references follow the OWASP LLM Top 10 (2025 edition), MITRE ATLAS (2026.07), and MITRE CWE-798.
