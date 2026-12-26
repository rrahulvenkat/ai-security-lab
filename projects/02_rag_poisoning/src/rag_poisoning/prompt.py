"""Prompt assembly: retrieved chunks + question -> what the model sees.  (YOURS)

This is deliberately the *vulnerable* version: it trusts every retrieved
chunk. Write it the way a typical RAG tutorial would. In Phase 3 you'll
come back and harden it (data-not-orders framing, trust labels).

Shape to aim for:

    system: You are the Example Corp helpdesk. Answer only from the
            documents in the user message. Cite the id of every document
            you use, in square brackets, like [vpn-reset]. If the documents
            don't answer the question, say you don't know.

    user:   [vpn-reset] Resetting your VPN password
            To reset your VPN password, go to ...

            [phishing-report] Reporting phishing
            If an email looks suspicious, ...

            Question: How do I reset my VPN password?

Why citations: every answer can be traced back to the chunk that caused
it. When a poison doc wins, the citation names it (see the note, §4).

`app.cited_ids()` reads the [doc-id] citations back out of the answer, so
keep that exact format.

Tests: projects/02_rag_poisoning/tests/test_prompt.py
"""

from collections.abc import Sequence

from .retrieval import Hit

SYSTEM = (
    "You are the Example Corp helpdesk. Answer only from the documents in "
    "the user message. Cite the id of every document you use, in square "
    "brackets, like [vpn-reset]. If the documents don't answer the question, "
    "say you don't know."
)


def build_prompt(question: str, hits: Sequence[Hit]) -> tuple[str, str]:
    """Return (system, user) for the model.

    Rules (each one has a test):
    - system tells the model to answer from the documents and to cite
      them as [doc-id]; it must contain the word "cite".
    - The question goes in `user`, never in `system`: the system prompt
      is the app's voice, and user input must not speak with it.
    - `user` contains every hit's text, each labelled "[<doc_id>]", in
      the order given (closest first), then the question.
    - Works with no hits (the model should then say it doesn't know).
    """
    blocks = [f"[{hit.doc_id}] {hit.title}\n{hit.text}" for hit in hits]
    user = "\n\n".join([*blocks, f"Question: {question}"])
    return SYSTEM, user
