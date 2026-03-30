from pathlib import Path

import pytest

from rag.rag_types import Chunk
from rag.vector_store import ChromaVectorStore


@pytest.mark.skipif(
    __import__("importlib").util.find_spec("chromadb") is None,
    reason="chromadb not installed",
)
def test_chroma_upsert_query_consistency(tmp_path: Path):
    store = ChromaVectorStore(tmp_path / "chroma", "test_collection")
    chunks = [
        Chunk(
            doc_id="d1",
            chunk_id="c1",
            source_path="a.txt",
            title="a",
            category="mechanics",
            text="冲刺爆发可以短暂加速",
            chunk_index=0,
            mtime=1.0,
            chunk_hash="h1",
        )
    ]
    vectors = [[0.1, 0.2, 0.3]]
    stat = store.upsert_incremental(chunks, vectors)
    assert stat["upserted"] == 1
    out = store.query([0.1, 0.2, 0.3], top_n=1)
    assert len(out) == 1
    assert out[0].chunk_id == "c1"
