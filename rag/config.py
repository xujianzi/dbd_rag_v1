from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(slots=True)
class RagConfig:
    data_dir: Path   
    chroma_persist_dir: Path
    chroma_collection: str
    manifest_path: Path
    embed_provider: str
    embed_model: str
    rerank_provider: str
    rerank_model: str
    generator_model: str
    local_embed_model: str
    local_rerank_model: str
    top_n_bm25: int
    top_n_vec: int
    candidate_k: int
    final_k: int
    chunk_size: int
    chunk_overlap: int
    api_key: str
    base_url: str | None = None


    @classmethod
    def from_env(cls) -> "RagConfig": 
        '''
        # 这种调用方式返回的是调用对象的实例 config = RagConfig.from_env()
        '''
        load_dotenv()
        data_dir = Path(os.getenv("RAG_DATA_DIR", "dbd_data"))
        chroma_persist_dir = Path(os.getenv("CHROMA_PERSIST_DIR", "output/chroma"))
        return cls(
            data_dir=data_dir,
            chroma_persist_dir=chroma_persist_dir,
            chroma_collection=os.getenv("CHROMA_COLLECTION", "dbd_chunks_v1"),
            manifest_path=chroma_persist_dir / "manifest.json",
            embed_provider=os.getenv("EMBED_PROVIDER", "openai"),
            embed_model=os.getenv("EMBED_MODEL", "text-embedding-3-small"),
            rerank_provider=os.getenv("RERANK_PROVIDER", "openai"),
            rerank_model=os.getenv("RERANK_MODEL", "text-embedding-3-small"),
            generator_model=os.getenv("GENERATOR_MODEL", "gpt-4.1-mini"),
            local_embed_model=os.getenv("LOCAL_EMBED_MODEL", "BAAI/bge-small-zh-v1.5"),
            local_rerank_model=os.getenv("LOCAL_RERANK_MODEL", "BAAI/bge-reranker-base"),
            top_n_bm25=int(os.getenv("TOP_N_BM25", "20")),
            top_n_vec=int(os.getenv("TOP_N_VEC", "20")),
            candidate_k=int(os.getenv("CANDIDATE_K", "30")),
            final_k=int(os.getenv("FINAL_K", "5")),
            chunk_size=int(os.getenv("CHUNK_SIZE", "500")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "100")),
            api_key=os.getenv("OPENAI_API_KEY", ""),
            base_url=os.getenv("DASHSCOPE_BASE_URL", None),
        )


__all__ = ["RagConfig"]
