from __future__ import annotations

from dataclasses import dataclass

@dataclass(slots=True) # 用于存储文档的分块信息 没有__dict__,内存显著下降  __slots__ 
class Chunk:
    """
    category: 分类（killers/survivors/mechanics）
    mtime: 文件修改时间（用于增量跟新）
    chunk_hash:内容哈希（用于判断内容是否变化)
    title: 文档标题
    """
    doc_id: str
    chunk_id: str
    source_path: str
    title: str
    category: str
    text: str
    chunk_index: int
    mtime: float  
    chunk_hash: str 


@dataclass(slots=True)
class RetrievalCandidate:

    chunk_id: str
    text: str
    source_path: str
    title: str
    category: str
    doc_id: str
    bm25_score: float = 0.0
    vector_score: float = 0.0
    rerank_score: float = 0.0
