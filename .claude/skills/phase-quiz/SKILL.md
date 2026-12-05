---
name: phase-quiz
description: A 5-question quiz on the concepts from the current phase or topic in the roadmap, one question at a time, with feedback.
disable-model-invocation: true
argument-hint: "[optional: a phase or topic, otherwise the current one]"
---

# Phase quiz

Topic: $ARGUMENTS

1. **Pick the topic.** If one is given above, use it. Otherwise use the
   first phase or project in `docs/ROADMAP.md` that still has unchecked
   boxes. Say which one you picked.

2. **Read what was actually covered**: that phase's code, README, notes,
   and its `docs/learning-log/` entries. Ask about what was built and
   learned here, not generic trivia.

3. **Five questions, one at a time.** Wait for my answer before the next.
   Mix the kinds:
   - one "explain why" (the root cause of something)
   - one "what would happen if…" (change a defence or an input, predict the result)
   - one "spot the bug" (a short snippet with a flaw, e.g. a detector
     that fires on quoting)
   - one mapping question (which ATT&CK / ATLAS / OWASP ID, and why)
   - one "explain it to a CISO in two sentences"

4. **After each answer:** say what was right, what was missing or wrong,
   and the key idea in one or two sentences. Point at the file or note
   that covers it.

5. **At the end:** the score, the one concept to revisit, and where to
   read about it. If I got 4 or 5, offer to tick the roadmap's
   `/phase-quiz` box.
