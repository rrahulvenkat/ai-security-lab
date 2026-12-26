"""Chunking: split a document into overlapping windows of words.  (YOURS)

Why chunk at all? An embedding is one vector for the whole text. Embed a
long page and its vector is a blur of every topic on it, so it matches no
question well. Small chunks give sharp vectors, but cut too small and a
chunk loses the context that makes it useful. Overlap keeps a sentence
that straddles a boundary whole in at least one chunk.

Worked example, size=4, overlap=1, text = "a b c d e f g h i j" (10 words):

    step = size - overlap = 3
    start 0 -> "a b c d"
    start 3 -> "d e f g"      ("d" is the overlap)
    start 6 -> "g h i j"      reaches the end: stop

Why it matters for this project: chunk size changes how a poison doc
ranks. A short poison doc that repeats the question is one sharp chunk;
the real page may be split and blurred. You'll see it in Phase 2.

Tests: projects/02_rag_poisoning/tests/test_chunking.py
"""


def chunk(text: str, size: int = 60, overlap: int = 15) -> list[str]:
    """Split `text` into chunks of at most `size` words.

    Rules (each one has a test):
    - Words are separated by any whitespace; chunks join words with one space.
    - Each chunk starts `size - overlap` words after the previous one, so
      neighbouring chunks share exactly `overlap` words.
    - Stop as soon as a chunk reaches the last word: no extra chunk that
      only repeats the tail.
    - Empty or whitespace-only text gives [].
    - Raise ValueError if size < 1, overlap < 0, or overlap >= size
      (that last one would never move forward).
    """
    if size < 1 or overlap < 0 or overlap >= size:
        raise ValueError("size must be positive and overlap must be in [0, size)")
    words = text.split()
    step = size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
    return chunks
