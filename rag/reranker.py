from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
from openai import OpenAI

from rag.bm25_retriever import cached_lcut
from rag.rag_types import RetrievalCandidate

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

class Reranker(ABC):
    @abstractmethod
    def rerank(self, query: str, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]:
        raise NotImplementedError


class OpenAIEmbeddingReranker(Reranker):
    """Rerank by query/doc embedding cosine similarity via OpenAI embeddings API."""

    def __init__(self, model: str) -> None:
        self._model = model
        self._client = OpenAI()

    def rerank(self, query: str, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]:
        if not candidates:
            return []

        payload = [query] + [c.text for c in candidates]
        resp = self._client.embeddings.create(model=self._model, input=payload)
        vectors = [np.array(item.embedding, dtype=np.float32) for item in resp.data]
        q = vectors[0]
        q = q / (np.linalg.norm(q) + 1e-9)

        reranked: list[RetrievalCandidate] = []
        for candidate, doc_vec in zip(candidates, vectors[1:], strict=True):
            d = doc_vec / (np.linalg.norm(doc_vec) + 1e-9)
            score = float(np.dot(q, d)) #  cosine similarity（余弦相似度) [-1, 1]
            candidate.rerank_score = score
            reranked.append(candidate)
        reranked.sort(key=lambda c: c.rerank_score, reverse=True)
        return reranked


class LocalTokenOverlapReranker(Reranker):
    def rerank(self, query: str, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]:
        if not candidates:
            return []
        q_tokens = set(cached_lcut(query))
        reranked: list[RetrievalCandidate] = []
        for cand in candidates:
            d_tokens = set(cached_lcut(cand.text))
            overlap = len(q_tokens & d_tokens)
            norm = len(q_tokens) if q_tokens else 1
            cand.rerank_score = overlap / norm
            reranked.append(cand)
        reranked.sort(key=lambda c: c.rerank_score, reverse=True)
        return reranked


class LocalBGEReranker(Reranker):
    """Cross-encoder reranker using a local BGE reranker model.

    Unlike bi-encoder embedding reranking, a cross-encoder concatenates
    (query, document) as a single input, runs the full transformer, and
    outputs a relevance score from a linear head on the [CLS] token.
    This is slower but significantly more accurate.

    Recommended models:
      - BAAI/bge-reranker-base   (Chinese-optimised, ~280 MB)
      - BAAI/bge-reranker-v2-m3  (multilingual, larger)
    """

    def __init__(self, model_name: str = "BAAI/bge-reranker-base") -> None:
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        self._model = AutoModelForSequenceClassification.from_pretrained(model_name).to(self._device)
        self._model.eval()

    def rerank(self, query: str, candidates: list[RetrievalCandidate]) -> list[RetrievalCandidate]:
        if not candidates:
            return []

        pairs = [[query, c.text] for c in candidates]

        with torch.no_grad():
            inputs = self._tokenizer(
                pairs,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            ).to(self._device)
            # logits shape: (num_candidates, 1) → flatten to (num_candidates,) bge 的过程是pair进模型->BLH->BH(取CLS)->B,1(Linear)[这里是模型出来的结果]
            logits = self._model(**inputs, return_dict=True).logits.view(-1).float()
            # sigmoid maps raw logits to [0, 1] relevance scores
            scores = torch.sigmoid(logits).tolist()

        for candidate, score in zip(candidates, scores):
            candidate.rerank_score = score

        candidates.sort(key=lambda c: c.rerank_score, reverse=True)
        return candidates


def create_reranker(provider: str, openai_model: str, local_model: str) -> Reranker:
    provider = provider.lower()
    if provider == "openai":
        return OpenAIEmbeddingReranker(model=openai_model)
    if provider == "local":
        return LocalBGEReranker(model_name=local_model)
    if provider == "token_overlap":
        return LocalTokenOverlapReranker()
    raise ValueError(f"Unsupported rerank provider: {provider}")
