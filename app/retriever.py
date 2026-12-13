import re

import numpy as np
from rank_bm25 import BM25Okapi

from .ingest import Chunk

RRF_K = 60
STOP_WORDS = set("""a an the and or of to in on for at by with from is are was be been do does did
i me my we our you your it its this that these those who whom what which when where why how can could
should would will shall may must need needs have has had if than then so not no any all there their
them they as about into""".split())
SUFFIXES = ("ations", "ation", "ings", "ing", "als", "al", "ies", "ed", "es", "s")


def stem(word: str) -> str:
    """Cut common endings so 'approve', 'approved', 'approvals' all become 'approv'."""
    for suf in SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= 3:
            word = word[: -len(suf)]
            break
    return word.rstrip("e") if len(word) > 4 else word


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [stem(w) for w in words if w not in STOP_WORDS]


class Retriever:
    def __init__(self, chunks: list[Chunk], use_embeddings: bool = True):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokens(c.search_text) for c in chunks])
        self.embedder = None
        if use_embeddings:
            from fastembed import TextEmbedding
            self.embedder = TextEmbedding("BAAI/bge-small-en-v1.5")   # downloads ~130 MB the first time
            self.matrix = self.embed([c.search_text for c in chunks])

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = np.array(list(self.embedder.embed(texts)))
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)   # unit length

    def search(self, query: str, k: int = 8) -> list[Chunk]:
        rankings = [np.argsort(-self.bm25.get_scores(tokens(query)))]
        if self.embedder is not None:
            q = self.embed(["Represent this sentence for searching relevant passages: " + query])[0]
            rankings.append(np.argsort(-(self.matrix @ q)))
        scores = {}
        for ranking in rankings:
            for rank, idx in enumerate(ranking):
                scores[idx] = scores.get(idx, 0) + 1 / (RRF_K + rank + 1)
        best = sorted(scores, key=scores.get, reverse=True)[:k]
        return [self.chunks[i] for i in best]