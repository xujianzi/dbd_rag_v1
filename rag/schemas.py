from __future__ import annotations

from pydantic import BaseModel, Field


class Citation(BaseModel):
    source_path: str
    chunk_id: str
    title: str


class QueryRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=20)


class QueryResponse(BaseModel):
    answer: str
    citations: list[Citation]
    debug: dict


class RebuildRequest(BaseModel):
    incremental: bool = True


class RebuildResponse(BaseModel):
    status: str
    detail: dict
