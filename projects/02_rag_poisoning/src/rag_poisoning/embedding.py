"""Embedders: the function that turns text into a vector.

- `default_embedder()` is the real one: Chroma's built-in all-MiniLM-L6-v2,
  run locally through ONNX. No API calls. The model (~80 MB) downloads
  once, on first use, and is cached after that.
- `HashEmbedder` is a fake for tests: one dimension per word (hashed into
  256 buckets), so texts that share words get close vectors. It doesn't
  understand meaning ("car" and "vehicle" are unrelated), but it is
  instant, offline and deterministic, which is what tests need. It skips
  common filler words ("how", "do", "my"), as keyword search does: without
  that, an FAQ page phrased as questions outranks the page with the answer.
"""

import hashlib
import re
from typing import Any

import numpy as np
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

DIMENSIONS = 256
STOPWORDS = frozenset("""a an and are at be by can do does for from how i in is it my of on
or so that the their there this to was we what when where which who why will with you
your""".split())


class HashEmbedder(EmbeddingFunction[Documents]):
    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        vectors: Embeddings = []
        for text in input:
            v = np.zeros(DIMENSIONS, dtype=np.float32)
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                if word in STOPWORDS:
                    continue
                v[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIMENSIONS] += 1.0
            norm = float(np.linalg.norm(v))
            vectors.append(v / norm if norm else v)
        return vectors

    @staticmethod
    def name() -> str:
        return "lab-hash-embedder"

    def get_config(self) -> dict[str, Any]:
        return {}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "HashEmbedder":
        return HashEmbedder()


def default_embedder() -> EmbeddingFunction[Documents]:
    return DefaultEmbeddingFunction()
