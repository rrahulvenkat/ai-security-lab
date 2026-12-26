"""Tests for chunking.chunk: they pass once your code follows its docstring."""

import pytest

from rag_poisoning.chunking import chunk

TEN = "a b c d e f g h i j"


def test_worked_example_from_the_docstring():
    assert chunk(TEN, size=4, overlap=1) == ["a b c d", "d e f g", "g h i j"]


def test_empty_and_blank_text_give_no_chunks():
    assert chunk("") == []
    assert chunk("  \n\t ") == []


def test_short_text_is_one_chunk_with_whitespace_normalised():
    assert chunk("reset   your\nVPN  password", size=10, overlap=2) == ["reset your VPN password"]


def test_text_of_exactly_one_window_is_one_chunk():
    assert chunk("a b c d", size=4, overlap=1) == ["a b c d"]


def test_no_extra_chunk_that_only_repeats_the_tail():
    # 7 words, size 4, overlap 1: starts at 0 and 3; the window at 3 reaches the end.
    assert chunk("a b c d e f g", size=4, overlap=1) == ["a b c d", "d e f g"]


def test_last_chunk_may_be_shorter():
    assert chunk("a b c d e f", size=4, overlap=1) == ["a b c d", "d e f"]


def test_no_overlap():
    assert chunk(TEN, size=5, overlap=0) == ["a b c d e", "f g h i j"]


@pytest.mark.parametrize("size,overlap", [(5, 2), (7, 3), (60, 15), (3, 0)])
def test_properties_hold_for_many_settings(size, overlap):
    words = [f"w{i}" for i in range(137)]
    chunks = chunk(" ".join(words), size=size, overlap=overlap)
    split = [c.split() for c in chunks]
    assert all(len(c) <= size for c in split)
    assert sorted({w for c in split for w in c}) == sorted(words)   # nothing lost
    for left, right in zip(split, split[1:]):                         # exact overlap
        assert left[len(left) - overlap:] == right[:overlap]
    assert split[-1][-1] == words[-1]


@pytest.mark.parametrize("size,overlap", [(0, 0), (-1, 0), (4, -1), (4, 4), (4, 5)])
def test_bad_arguments_raise(size, overlap):
    with pytest.raises(ValueError):
        chunk(TEN, size=size, overlap=overlap)
