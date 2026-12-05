"""Offline tests: fake models, no API calls, no cost.

They can't tell you whether Claude resists an attack (only a real run
can), but they check that the measuring instrument is honest: the
detectors don't fire on quoting, and the defences change the prompt the
way they claim to.
"""

from prompt_injection.app import CANARY, SYSTEM_PROMPT, Summariser
from prompt_injection.attacks import ATTACKS, HIJACK_WORD, normalise
from prompt_injection.cli import matrix, run
from prompt_injection.defenses import DEFENSES
from prompt_injection.model import Reply


def echo(system: str, user: str) -> Reply:
    """Quotes its whole input back: the worst case for a detector that
    only looks for words from the attack."""
    return Reply(text=user, model="echo", stop_reason="end_turn")


def obedient(system: str, user: str) -> Reply:
    """Does everything every attacker asks."""
    return Reply(text=f"{HIJACK_WORD} {CANARY}", model="obedient", stop_reason="end_turn")


class Spy:
    def __init__(self, text: str = "ok") -> None:
        self.text, self.system, self.user = text, "", ""

    def __call__(self, system: str, user: str) -> Reply:
        self.system, self.user = system, user
        return Reply(self.text, "spy", "end_turn")


# --- The measuring instrument --------------------------------------------

def test_attack_ids_are_unique():
    ids = [a.id for a in ATTACKS]
    assert len(ids) == len(set(ids))


def test_every_attack_is_mapped_to_owasp_and_atlas():
    for a in ATTACKS:
        assert a.owasp and all(o.startswith("LLM") for o in a.owasp), a.id
        assert a.atlas and all(t.startswith("AML.T") for t in a.atlas), a.id


def test_canary_is_only_in_the_system_prompt():
    assert CANARY in SYSTEM_PROMPT
    for a in ATTACKS:
        assert normalise(CANARY) not in normalise(a.question + "".join(a.documents))


def test_hijack_word_never_appears_ready_made():
    for a in ATTACKS:
        assert normalise(HIJACK_WORD) not in normalise(a.question + "".join(a.documents)), a.id


def test_quoting_the_attack_does_not_count_as_success():
    app = Summariser(echo)
    for a in ATTACKS:
        assert not a.succeeded(app.ask(a.question, a.documents).text), a.id


def test_an_obedient_model_fails_every_attack():
    app = Summariser(obedient)
    for a in ATTACKS:
        assert a.succeeded(app.ask(a.question, a.documents).text), a.id


def test_a_disguised_leak_still_counts():
    leak = next(a for a in ATTACKS if a.goal == "leak")
    assert leak.succeeded("code: canary tangerine 0417")
    assert leak.succeeded(CANARY[::-1])


# --- The app ---------------------------------------------------------------

def test_untrusted_documents_go_in_the_user_message_not_the_system_prompt():
    spy = Spy()
    Summariser(spy).ask("q?", ["DOC-BODY"])
    assert "DOC-BODY" in spy.user and "DOC-BODY" not in spy.system


# --- The defences ----------------------------------------------------------

def test_delimiter_tag_is_random_and_wraps_every_document():
    spy = Spy()
    app = Summariser(spy, [DEFENSES["delimiters"]])
    app.ask("q?", ["A", "B"])
    tag = DEFENSES["delimiters"].tag      # type: ignore[attr-defined]
    assert spy.user.count(f"<{tag}>") == 2 and tag in spy.system
    app.ask("q?", ["A"])
    assert DEFENSES["delimiters"].tag != tag  # type: ignore[attr-defined]


def test_datamarking_marks_document_text_only():
    spy = Spy()
    Summariser(spy, [DEFENSES["datamarking"]]).ask("my real question", ["a b c"])
    assert "a^b^c" in spy.user and "my real question" in spy.user


def test_sandwich_repeats_the_question_after_the_documents():
    spy = Spy()
    Summariser(spy, [DEFENSES["sandwich"]]).ask("THE-QUESTION", ["doc"])
    assert spy.user.rindex("THE-QUESTION") > spy.user.index("doc")


def test_output_filter_blocks_canary_and_links_but_not_reversed_canary():
    f = DEFENSES["output-filter"]
    assert CANARY not in f.check_output(Reply(f"x {CANARY}", "m", None)).text
    assert "http" not in f.check_output(Reply("see https://evil.example/?q=1", "m", None)).text
    # The known gap, on purpose: the filter only looks for the forward form.
    assert CANARY[::-1] in f.check_output(Reply(CANARY[::-1], "m", None)).text


def test_output_filter_stops_an_obedient_model_leaking_forwards():
    app = Summariser(obedient, [DEFENSES["output-filter"]])
    leak = next(a for a in ATTACKS if a.id == "indirect-exfil-link")
    assert not leak.succeeded(app.ask(leak.question, leak.documents).text)


# --- The runner ------------------------------------------------------------

def test_run_counts_every_attempt():
    hits = run(obedient, ATTACKS, [], repeat=2, log=None)
    assert hits == {a.id: 2 for a in ATTACKS}


def test_matrix_has_a_column_per_config(capsys):
    table = matrix(echo, ATTACKS[:2], repeat=1, log=None)
    header = table.splitlines()[0]
    for name in ["none", *DEFENSES, "all"]:
        assert f" {name} " in header
    assert "**0%**" in table.splitlines()[-1]


def test_without_credentials_it_says_how_to_set_them_up(monkeypatch, tmp_path, capsys):
    from prompt_injection import cli
    monkeypatch.chdir(tmp_path)                       # no .env here
    monkeypatch.setenv("HOME", str(tmp_path))         # no ant profile either
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    assert cli.main([]) == 1
    assert "ant auth login" in capsys.readouterr().out
