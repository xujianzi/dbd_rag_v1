from __future__ import annotations

import time

from openai import OpenAI

from rag.bm25_retriever import BM25Retriever
from rag.config import RagConfig
from rag.data_loader import load_chunks
from rag.embedding import create_embedder
from rag.reranker import create_reranker
from rag.schemas import Citation, QueryResponse
from rag.rag_types import RetrievalCandidate
from rag.vector_store import ChromaVectorStore


def merge_candidates(
    bm25_hits: list[RetrievalCandidate],
    vector_hits: list[RetrievalCandidate],
    candidate_k: int,
    rrf_k: int = 60,
) -> list[RetrievalCandidate]:
    # 先建立 chunk_id → candidate 的映射，顺便记录各自的 RRF 分数
    # RRF score = 1/(k + rank)，rank 从 1 开始
    # 两路各自贡献分数，最终加总
    rrf_scores: dict[str, float] = {}
    merged: dict[str, RetrievalCandidate] = {}

    for rank, hit in enumerate(bm25_hits, start=1):
        # 同一个 chunk 可能被两路都命中，第二次遇到它时需要把分数累加而不是覆盖
        rrf_scores[hit.chunk_id] = rrf_scores.get(hit.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
        merged[hit.chunk_id] = hit

    for rank, hit in enumerate(vector_hits, start=1):
        rrf_scores[hit.chunk_id] = rrf_scores.get(hit.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
        existing = merged.get(hit.chunk_id)
        if not existing:
            merged[hit.chunk_id] = hit
        else:
            existing.vector_score = max(existing.vector_score, hit.vector_score)

    blended = list(merged.values())
    blended.sort(key=lambda c: rrf_scores[c.chunk_id], reverse=True)
    return blended[:candidate_k]

def build_client(config: RagConfig) -> OpenAI:
    """
    Build OpenAI client.
    """
    api_key = config.api_key
    
    if not api_key:
        sys.exit(
            "ERROR: No API key found.\n"
            "Set DASHSCOPE_API_KEY (or OPENAI_API_KEY) in your environment or .env file."
        )
    kwargs = {"api_key":api_key}
    if config.base_url:
        kwargs["base_url"] = config.base_url
    return OpenAI(**kwargs)

class HybridRAGPipeline:
    def __init__(self, config: RagConfig | None = None) -> None:
        self.config = config or RagConfig.from_env()
        self.embedder = create_embedder(
            provider=self.config.embed_provider,
            openai_model=self.config.embed_model,
            local_model=self.config.local_embed_model,
        )
        self.reranker = create_reranker(
            provider=self.config.rerank_provider,
            openai_model=self.config.rerank_model,
            local_model=self.config.local_rerank_model,
        )
        self.vector_store = ChromaVectorStore(
            persist_dir=self.config.chroma_persist_dir,
            collection_name=self.config.chroma_collection,
        )
        self._chunks = []
        self.bm25 = BM25Retriever([])

    def build_index(self, incremental: bool = True) -> dict[str, int]:
        self._chunks = load_chunks(
            data_dir=self.config.data_dir,
            chunk_size=self.config.chunk_size,
            chunk_overlap=self.config.chunk_overlap,
        )
        self.bm25 = BM25Retriever(self._chunks)
        vectors = self.embedder.embed_texts([c.text for c in self._chunks])

        if not incremental:
            self.vector_store.delete_all()
        stat = self.vector_store.upsert_incremental(self._chunks, vectors)
        return stat

    def _generate_answer(self, query: str, context_chunks: list[RetrievalCandidate]) -> str:
        if not context_chunks:
            return "未检索到足够证据，请尝试更具体的问题。"

        context = "\n\n".join(
            f"[{idx+1}] {c.text}" for idx, c in enumerate(context_chunks)
        )
        prompt = (
            "你是 Dead by Daylight 游戏知识助手。"
            "请仅根据提供的证据回答，避免编造；"
            "若证据不足请明确说明。\n\n"
            f"问题: {query}\n\n证据:\n{context}\n\n回答:"
        )

        try:
            client = build_client(self.config)
            resp = client.responses.create(
                model=self.config.generator_model,
                input=prompt,
            )
            if hasattr(resp, "output_text") and resp.output_text:
                return resp.output_text.strip()
            return "\n".join(context.splitlines()[:3])
        except Exception:
            # Keep pipeline usable even without API key.
            return "\n".join(context.splitlines()[:3])

    def query(self, query: str, top_k: int | None = None) -> QueryResponse:
        t0 = time.perf_counter()
        if not self._chunks:
            self.build_index(incremental=True)

        final_k = top_k or self.config.final_k
        bm25_hits = self.bm25.retrieve(query, top_n=self.config.top_n_bm25)
        query_vec = self.embedder.embed_query(query)
        vector_hits = self.vector_store.query(query_vec, top_n=self.config.top_n_vec)

        merged = merge_candidates(
            bm25_hits=bm25_hits,
            vector_hits=vector_hits,
            candidate_k=self.config.candidate_k,
        )
        reranked = self.reranker.rerank(query, merged)
        final_hits = reranked[:final_k]
        # for hit in final_hits:
        #     hit.text = hit.text.strip()
        #     print(f"{hit.title}-{hit.bm25_score:.4f}-{hit.vector_score:.4f}-{hit.rerank_score:.4f} :{hit.text}")
        #     print("======"*10)
        answer = self._generate_answer(query, final_hits)
        citations = [
            Citation(source_path=c.source_path, chunk_id=c.chunk_id, title=c.title)
            for c in final_hits
        ]
        latency_ms = (time.perf_counter() - t0) * 1000
        debug = {
            "bm25_hits": len(bm25_hits),
            "vector_hits": len(vector_hits),
            "rerank_scores": {c.chunk_id: c.rerank_score for c in final_hits},
            "latency_ms": round(latency_ms, 2),
        }
        return QueryResponse(answer=answer, citations=citations, debug=debug)

if __name__ == "__main__":
    pipeline = HybridRAGPipeline()
    
    # pipeline.build_index(incremental=True)
    question = "梅格·托马斯的背景故事"
    response = pipeline.query(question)
    print(response.answer)
    print(response.debug)
    print(response.citations)