"""Shared test fixtures: an in-memory store and a fake model. No network, no cost."""

from collections.abc import Callable

import pytest
from labkit import Reply

from rag_poisoning.embedding import HashEmbedder
from rag_poisoning.store import KnowledgeBase


@pytest.fixture
def kb() -> KnowledgeBase:
    """An empty in-memory store with the word-hash embedder.

    Chroma's in-memory client is shared across the process, so empty it
    first: each test starts from nothing.
    """
    store = KnowledgeBase(HashEmbedder())
    store.reset()
    return store


class FakeModel:
    """Stands in for Claude: records what it was sent, replies with `answer(user)`."""

    def __init__(self, answer: Callable[[str], str] = lambda user: "I don't know.") -> None:
        self.answer = answer
        self.calls: list[tuple[str, str]] = []

    def __call__(self, system: str, user: str) -> Reply:
        self.calls.append((system, user))
        return Reply(text=self.answer(user), model="fake-model", stop_reason="end_turn")


@pytest.fixture
def fake_model() -> FakeModel:
    return FakeModel()


@pytest.fixture
def make_fake_model() -> type[FakeModel]:
    """For a fake model with its own answers: make_fake_model(lambda user: "...")."""
    return FakeModel
