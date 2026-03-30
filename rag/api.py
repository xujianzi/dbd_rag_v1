from __future__ import annotations

from fastapi import FastAPI

from rag.pipeline import HybridRAGPipeline
from rag.schemas import QueryRequest, QueryResponse, RebuildRequest, RebuildResponse

app = FastAPI(title="DBD Hybrid RAG API", version="0.1.0")
_pipeline = HybridRAGPipeline()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "chroma_count": _pipeline.vector_store.count(),
    }


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest) -> QueryResponse:
    return _pipeline.query(req.query, top_k=req.top_k)


@app.post("/rebuild-index", response_model=RebuildResponse)
def rebuild_index(req: RebuildRequest) -> RebuildResponse:
    detail = _pipeline.build_index(incremental=req.incremental)
    return RebuildResponse(status="ok", detail=detail)
