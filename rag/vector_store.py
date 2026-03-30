from __future__ import annotations

import json
from pathlib import Path

from rag.rag_types import Chunk, RetrievalCandidate

import chromadb

class ChromaVectorStore:
    def __init__(self, persist_dir: Path, collection_name: str):
        """
        manifest.json  ← 记录上次构建时每个 chunk_id 的 mtime + chunk_hash
        """
        persist_dir.mkdir(parents=True, exist_ok=True)
        self._manifest_path = persist_dir / "manifest.json"
        self._client = chromadb.PersistentClient(path=str(persist_dir))
        self._collection = self._client.get_or_create_collection(name=collection_name)

    def _load_manifest(self) -> dict[str, dict]:
        if not self._manifest_path.exists():
            return {}
        return json.loads(self._manifest_path.read_text(encoding="utf-8"))

    def _save_manifest(self, manifest: dict[str, dict]) -> None:
        self._manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def upsert_incremental(self, chunks: list[Chunk], vectors: list[list[float]]) -> dict[str, int]:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors size mismatch")

        previous = self._load_manifest()
        current = {
            c.chunk_id: {
                "source_path": c.source_path,
                "mtime": c.mtime,
                "chunk_hash": c.chunk_hash,
                "doc_id": c.doc_id,
            }
            for c in chunks
        }

        removed_ids = [cid for cid in previous if cid not in current]
        if removed_ids:
            self._collection.delete(ids=removed_ids)

        to_upsert_idx: list[int] = []
        for idx, chunk in enumerate(chunks):
            old = previous.get(chunk.chunk_id)
            if not old or old.get("chunk_hash") != chunk.chunk_hash or old.get("mtime") != chunk.mtime:
                # chunkid更改，哈希值更改或者mtime更改，都需要重新构建
                to_upsert_idx.append(idx)

        if to_upsert_idx:
            ids = [chunks[i].chunk_id for i in to_upsert_idx]
            docs = [chunks[i].text for i in to_upsert_idx]
            embeds = [vectors[i] for i in to_upsert_idx]
            metas = [
                {
                    "source_path": chunks[i].source_path,
                    "title": chunks[i].title,
                    "doc_id": chunks[i].doc_id,
                    "chunk_id": chunks[i].chunk_id,
                    "category": chunks[i].category,
                }
                for i in to_upsert_idx
            ]
            self._collection.upsert(ids=ids, embeddings=embeds, documents=docs, metadatas=metas)

        self._save_manifest(current)
        return {
            "upserted": len(to_upsert_idx),
            "removed": len(removed_ids),
            "total": len(chunks),
        }

    def query(
        self,
        query_vector: list[float],
        top_n: int,
        where: dict | None = None,
    ) -> list[RetrievalCandidate]:
        if top_n <= 0:
            return []
        res = self._collection.query(
            query_embeddings=[query_vector],
            n_results=top_n,
            include=["documents", "metadatas", "distances"],
            where=where,
        )
        # res 返回的是 dict[str, list[list]] 加【0】表示第一个 query 的结果
        ids = res.get("ids", [[]])[0] 
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        distances = res.get("distances", [[]])[0]

        candidates: list[RetrievalCandidate] = []
        for idx, chunk_id in enumerate(ids):
            meta = metas[idx] if idx < len(metas) and metas[idx] else {}
            doc = docs[idx] if idx < len(docs) else ""
            dist = distances[idx] if idx < len(distances) else 0.0
            score = 1.0 / (1.0 + float(dist)) # 伪相似度分数 1/(1+dist)，dist 越小，分数越高 ,cosinesim = 1 - dist
            candidates.append(
                RetrievalCandidate(
                    chunk_id=chunk_id,
                    text=doc,
                    source_path=str(meta.get("source_path", "")),
                    title=str(meta.get("title", "")),
                    category=str(meta.get("category", "")),
                    doc_id=str(meta.get("doc_id", "")),
                    vector_score=score,
                )
            )
        return candidates

    def count(self) -> int:
        return int(self._collection.count())

    def delete_all(self) -> None:
        self._collection.delete(where={})
        self._save_manifest({})
