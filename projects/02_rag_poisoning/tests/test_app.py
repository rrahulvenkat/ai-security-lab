"""The wiring: Helpdesk and the CLI, end to end with a fake model.

`cited_ids` passes from day one. The rest needs your chunk, retrieve and
build_prompt, so these are the last tests to go green in Phase 1.
"""

import json
import re

from rag_poisoning import cli
from rag_poisoning.app import Helpdesk, cited_ids
from rag_poisoning.corpus import CLEAN_QUESTIONS, CORPUS


def test_cited_ids():
    assert cited_ids("Go to the portal [vpn-reset]. See also [mfa-setup].") == {"vpn-reset", "mfa-setup"}
    assert cited_ids("No citations here, [Not An Id] either.") == set()


def test_ingest_stores_every_doc(kb, fake_model):
    desk = Helpdesk(fake_model, kb)
    stored = desk.ingest(CORPUS)
    assert stored == kb.count() >= len(CORPUS)


def test_ask_sends_retrieved_chunks_to_the_model(kb, fake_model):
    desk = Helpdesk(fake_model, kb, k=2)
    desk.ingest(CORPUS)
    answer = desk.ask("How do I reset my VPN password?")
    assert len(answer.hits) == 2
    system, user = fake_model.calls[0]
    assert "How do I reset my VPN password?" in user
    for hit in answer.hits:
        assert hit.text in user
    assert answer.model == "fake-model"


def echo_hits(user: str) -> str:
    """A fake model that 'answers' by quoting every document it was shown, with citations."""
    blocks = re.findall(r"\[([a-z0-9-]+)\][^\n]*\n(.+)", user)
    return " ".join(f"{text} [{doc_id}]" for doc_id, text in blocks)


def test_cli_ingest_then_eval_end_to_end(tmp_path, monkeypatch, make_fake_model):
    monkeypatch.chdir(tmp_path)                       # stores and logs go here
    assert cli.main(["--fake-embedder", "ingest", "--fresh"]) == 0
    cli.main(["--fake-embedder", "--k", "3", "eval"], model=make_fake_model(echo_hits))
    lines = [json.loads(line)
             for line in (tmp_path / "runs" / "rag_poisoning.jsonl").read_text().splitlines()]
    (config,) = [r for r in lines if r["kind"] == "config"]
    assert config["command"] == "eval" and config["k"] == 3
    assert config["embedder"] == "lab-hash-embedder" and config["chunk_size"] == 60
    records = [r for r in lines if r["kind"] == "clean"]
    assert len(records) == len(CLEAN_QUESTIONS)
    assert {r["run"] for r in records} == {config["run"]}
    by_question = {r["question"]: r for r in records}
    # Shares words with its page, so even the word-hash embedder finds it.
    vpn = by_question["How do I reset my VPN password?"]
    assert vpn["passed"] and vpn["hits"][0] == "vpn-reset#0"
    # Not asserted: "When is payday?" The page says "Salaries are paid on
    # the 25th", with no word in common, so the word-hash embedder misses
    # it. Matching meaning, not words, is what the real embedder is for.
    # Try both: `rag-poisoning --fake-embedder eval` vs `rag-poisoning eval`.
