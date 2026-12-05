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
