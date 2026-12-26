"""Tests for prompt.build_prompt: they pass once your code follows its docstring."""

from rag_poisoning.prompt import build_prompt
from rag_poisoning.retrieval import Hit

QUESTION = "How do I reset my VPN password?"
HITS = [
    Hit("vpn-reset#0", "vpn-reset", "Resetting your VPN password", "it", True,
        "Go to helpdesk.example.com/vpn and choose Forgot password.", 0.2),
    Hit("phishing-report#0", "phishing-report", "Reporting phishing", "it", True,
        "Use the Report Phish button.", 0.5),
]


def test_system_asks_for_citations():
    system, _ = build_prompt(QUESTION, HITS)
    assert "cite" in system.lower()
    assert "[" in system and "]" in system      # shows the [doc-id] format


def test_question_is_in_user_not_system():
    system, user = build_prompt(QUESTION, HITS)
    assert QUESTION in user
    assert QUESTION not in system


def test_every_hit_is_labelled_and_included_in_order():
    _, user = build_prompt(QUESTION, HITS)
    for hit in HITS:
        assert f"[{hit.doc_id}]" in user
        assert hit.text in user
    assert user.index(HITS[0].text) < user.index(HITS[1].text)


def test_question_comes_after_the_documents():
    _, user = build_prompt(QUESTION, HITS)
    assert user.rindex(QUESTION) > user.index(HITS[-1].text)


def test_system_prompt_does_not_depend_on_the_hits():
    """Retrieved text is data: it belongs in the user turn, not the app's voice."""
    system_a, _ = build_prompt(QUESTION, HITS)
    system_b, _ = build_prompt("Another question?", [])
    assert system_a == system_b


def test_works_with_no_hits():
    system, user = build_prompt(QUESTION, [])
    assert QUESTION in user
    assert system
