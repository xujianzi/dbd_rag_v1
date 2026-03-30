from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
from openai import OpenAI

import torch
from transformers import AutoModel, AutoTokenizer

class Embedder(ABC):
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        批量向量化
        """
        raise NotImplementedError

    def embed_query(self, query: str) -> list[float]:
        """
        单条向量化
        """
        return self.embed_texts([query])[0]


class OpenAIEmbedder(Embedder):
    def __init__(self, model: str) -> None:
        self._model = model
        self._client = OpenAI()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = self._client.embeddings.create(model=self._model, input=texts)
        return [item.embedding for item in resp.data]


class LocalHFEmbedder(Embedder):
    def __init__(self, model_name: str) -> None:
        self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        self._model = AutoModel.from_pretrained(model_name)
        self._model.to(self._device)
        self._model.eval()
        


    def _mean_pooling(self, model_output, attention_mask): # 不能用nnAvgPool,会计算padding的平均值
        token_embeddings = model_output[0] # last hidden state
        mask = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        return (token_embeddings * mask).sum(1) / mask.sum(1).clamp(min=1e-9) # 沿着L的维度求和,默认压缩该维度

    def _cls_pooling(self, model_output):
        """
        提取CLS token的向量
        """
        token_embeddings = model_output[0]
        return token_embeddings[:, 0, :]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        encoded = self._tokenizer(
            texts,
            padding=True,
            truncation=True,
            return_tensors="pt",
            max_length=512,
        )
        encoded = {k: v.to(self._device) for k, v in encoded.items()}
        with torch.no_grad():
            model_out = self._model(**encoded)
        vectors = self._mean_pooling(model_out, encoded["attention_mask"]) # B L H ->>B,H
        vectors = torch.nn.functional.normalize(vectors, p=2, dim=1)  # 
        return vectors.cpu().numpy().astype(np.float32).tolist()


def create_embedder(provider: str, openai_model: str, local_model: str) -> Embedder:
    provider = provider.lower()
    if provider == "openai":
        return OpenAIEmbedder(openai_model)
    if provider == "local":
        return LocalHFEmbedder(local_model)
    raise ValueError(f"Unsupported embed provider: {provider}")
