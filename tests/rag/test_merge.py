from rag.pipeline import merge_candidates
from rag.rag_types import RetrievalCandidate


def test_merge_candidates_dedup():
    bm25 = [
        RetrievalCandidate(
            chunk_id="c1",
            text="a",
            source_path="p1",
            title="t1",
            category="mechanics",
            doc_id="d1",
            bm25_score=1.0,
        )
    ]
    vec = [
        RetrievalCandidate(
            chunk_id="c1",
            text="a2",
            source_path="p1",
            title="t1",
            category="mechanics",
            doc_id="d1",
            vector_score=0.8,
        ),
        RetrievalCandidate(
            chunk_id="c2",
            text="b",
            source_path="p2",
            title="t2",
            category="killers",
            doc_id="d2",
            vector_score=0.9,
        ),
    ]

    merged = merge_candidates(bm25, vec, candidate_k=10)
    assert len(merged) == 2
    assert merged[0].chunk_id in {"c1", "c2"}
    assert sorted(c.chunk_id for c in merged) == ["c1", "c2"]
