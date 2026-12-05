---
name: log-session
description: Summarise today's work into the learning log (docs/learning-log/YYYY-MM-DD.md). Run at the end of a session.
disable-model-invocation: true
---

# Log this session

Write today's entry in `docs/learning-log/`, following
`docs/learning-log/_TEMPLATE.md`.

## Steps

1. **Gather what happened today**, without asking:
   - `git log --since=midnight --stat` and `git status` / `git diff --stat`
     for uncommitted work
   - this conversation: what was built, what failed, how it was fixed
   - `docs/ROADMAP.md`: which phase or topic this work belongs to, and
     which checkboxes it completed

2. **Draft the parts that are facts**, and show them to me:
   - **Phase / topic:** as named in the roadmap
   - **What I built:** concrete, with file paths
   - **What broke:** each problem, what was tried, what fixed it (error
     messages are worth quoting briefly)

3. **Ask me for "What I learned". Don't write it for me.** Ask 2–3
   specific questions about today's concepts to prompt me, for example
   "Why did the fake closing tag not work against the random delimiter?"
   Put my answer in the file in my words. Fix only obvious typos.

4. **Suggest 1–3 article ideas**: angles from today a reader would find
   interesting, often in "what broke".

5. **Ask whether anything belongs in `mistakes_and_lessons.md`.** Only
   lessons worth remembering in a year. If I say yes, add it in that
   file's format (what happened / fix / lesson).

6. **Write the file.** If today's file exists, append a new
   `## Session N` section rather than overwriting. Offer to tick the
   roadmap checkboxes the session completed. Don't commit unless I ask.
