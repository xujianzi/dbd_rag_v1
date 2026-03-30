from rag.reranker import LocalTokenOverlapReranker
from rag.rag_types import RetrievalCandidate


def test_local_reranker_deterministic():
    reranker = LocalTokenOverlapReranker()
    query = "冲刺爆发 速度"
    candidates = [
        RetrievalCandidate("a", "冲刺爆发提升速度", "p", "t", "c", "d"),
        RetrievalCandidate("b", "这是另一个技能描述", "p", "t", "c", "d"),
    ]
    out1 = reranker.rerank(query, [c for c in candidates])
    out2 = reranker.rerank(query, [c for c in candidates])
    assert [c.chunk_id for c in out1] == [c.chunk_id for c in out2]
