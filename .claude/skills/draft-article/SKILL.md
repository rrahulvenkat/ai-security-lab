---
name: draft-article
description: Turn a topic's learning-log entries and code into a Medium article outline with questions, using the article template. Outline only; I write the article.
disable-model-invocation: true
argument-hint: "[article number or topic, e.g. 2 or 'prompt injection']"
---

# Draft an article outline

Article: $ARGUMENTS

**Outline and questions only. Never write paragraphs of prose.** I write
the article in my own voice; your job is to gather the material and ask
the questions that pull my understanding out.

## Steps

1. **Find the article** in `docs/CONTENT_PLAN.md` (by number or topic) and
   its phase or project in `docs/ROADMAP.md`. If it's ambiguous, ask.

2. **Gather the material:**
   - every `docs/learning-log/*.md` entry whose "Phase / topic" matches
   - the project's README (especially **Results**) and its code
   - the matching note in `notes/`, if there is one
   - `mistakes_and_lessons.md` entries for this topic

3. **Write the outline** to `docs/articles/NN-short-title.md`, with one
   section per step of the article template in `docs/CONTENT_PLAN.md`
   (Threat → Why it matters → Root cause → Lab setup → Simulate → Detect
   → Defend → Measure → CISO summary → Repo link). In each section:
   - **Material:** bullet points of facts, numbers, file paths and short
     code snippets worth showing, each with its source
   - **Questions for me:** 2–3 questions whose answers become the prose,
     e.g. "What surprised you about the baseline success rate?"
   - **Missing:** anything the section needs that doesn't exist yet,
     e.g. "no results table yet: run the matrix first"

4. **Add at the top:** a working title and two alternatives, the
   ATT&CK / ATLAS / OWASP IDs to name, and a one-line idea for the
   LinkedIn post that will link to it.

5. **Tell me what's missing** before I can write it, then stop. Don't
   draft paragraphs even if asked to "just start it"; offer more
   questions instead.
