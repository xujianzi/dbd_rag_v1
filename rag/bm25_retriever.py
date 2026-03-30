from __future__ import annotations

from functools import lru_cache

import jieba
import numpy as np
from rank_bm25 import BM25Okapi

from rag.rag_types import Chunk, RetrievalCandidate


@lru_cache(maxsize=10_000)
def cached_lcut(text: str) -> tuple[str, ...]:
    return tuple(jieba.lcut(text))


class BM25Retriever:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self._tokens = [list(cached_lcut(c.text)) for c in chunks]
        self._model = BM25Okapi(self._tokens if self._tokens else [[""]])

    def retrieve(self, query: str, top_n: int) -> list[RetrievalCandidate]:
        if not self.chunks:
            return []
        query_tokens = list(cached_lcut(query))
        scores = self._model.get_scores(query_tokens)
        top_n = max(0, min(top_n, len(self.chunks)))
        top_idx = np.argsort(scores)[::-1][:top_n] # [start : end : step] [None : None : -1]

        results: list[RetrievalCandidate] = []
        for idx in top_idx:
            chunk = self.chunks[int(idx)]
            results.append(
                RetrievalCandidate(
                    chunk_id=chunk.chunk_id,
                    text=chunk.text,
                    source_path=chunk.source_path,
                    title=chunk.title,
                    category=chunk.category,
                    doc_id=chunk.doc_id,
                    bm25_score=float(scores[int(idx)]),
                )
            )
        return results

