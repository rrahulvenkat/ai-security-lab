# Mistakes and lessons

The lessons worth remembering a year from now. Day-to-day notes go in
[docs/learning-log/](docs/learning-log/); only the best of them end up here.

## Setting up the workspace

### A secret scanner that reported one key twice

**What happened:** to test the pre-commit hook, I staged a fake Anthropic
key. The commit was blocked, which was right, but the report listed the
key twice: once as an Anthropic key, and once as an "OpenAI-style" key,
because that pattern (`sk-` followed by 32 characters) matches
`sk-ant-...` too.

**Fix:** a negative lookahead, `sk-(?!ant-)`, which means "`sk-` not
followed by `ant-`".

**Lesson:** a detector's patterns overlap more than you expect. Test
each one against the others' examples, not only its own. Duplicate
alerts look harmless, but they train people to skim the output.

### Test strings that look like real secrets

**What to watch for:** a test that checks "the key is never printed"
needs a fake key. If the fake is long enough to look real, the secret
guard blocks your own test file. The scanner's patterns need 32 or more
characters after the prefix, and the fakes in the tests are shorter.
Real keys are much longer than that, so nothing real slips through.

## Planning the project

### Asking for work before giving the full context

**What happened:** I asked Claude to scaffold a prompt injection project
before sharing my full plan: the SOC agent, the phases, and how I wanted
to learn (skeletons with TODOs, not finished code). The first scaffold
was built for a different project and broke my own teaching rule. We
had to stop, discuss deleting it, and rework it into project 01.

**Fix:** shared the whole plan, agreed it before any more code was
written, and recorded it in `CLAUDE.md` so every session starts with it.

**Lesson:** give the full context (goal, constraints, how you want to
work) before asking for the first piece of work. Ask for a plan first,
and agree it before anything is built.

## Project 01 · Prompt injection

### A 0% baseline means the defences weren't tested

**What happened:** the first full matrix (315 attempts) showed 0% attack
success with no defences at all: Opus 5.5 resisted every attack. So every
defence also scored 0%, and the run said nothing about whether any of
them work. It looked like a good result, but it was an experiment that
couldn't measure what it was built to measure.

**Fix:** not fixed yet. The next runs need a baseline that fails: stronger
attacks, or the same attacks against a weaker model (`claude-haiku-5-5`).

**Lesson:** measure the baseline before measuring the defences. If the
attack doesn't work with no defence, a defence can't show it stops it.
This is a floor effect. "0% everywhere" means "not measured", not "secure".

### A framework ID that was right, but not specific enough

**What happened:** the threat model for the summariser cited two IDs
from memory. CWE-798 was glossed as "hard-coded/exposed credentials",
but MITRE's title is "Use of Hard-coded Credentials". It does not cover
a key leaked into logs or output (probably CWE-532 or CWE-200; not yet
checked against MITRE). LLM10 was
right for the 2025 OWASP list ("Unbounded Consumption"), but OWASP also
publishes a 2026 list that renumbers the entries. There, Unbounded
Consumption is LLM06 and LLM10 is Improper Output Handling. LLM05 and
LLM07 shift too.

**Fix:** checked both IDs against the official pages, corrected the
CWE gloss, and pinned the edition on every OWASP ID (`LLM10:2025`), with
an edition note in the doc.

**Lesson:** a framework ID needs an edition and a scope, not just a
number. Check the official page, write the year on OWASP IDs, and make
sure the entry's scope matches the actual finding. An ID that is
correct but too vague misleads anyone who checks it against the
current list.
