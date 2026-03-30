from __future__ import annotations

from pathlib import Path

from rag.chunking import iter_chunk_pairs, split_text, stable_chunk_id, text_hash
from rag.rag_types import Chunk


def load_chunks(
    data_dir: Path,
    chunk_size: int,
    chunk_overlap: int,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for file_path in sorted(data_dir.rglob("*.txt")):
        raw_text = file_path.read_text(encoding="utf-8")
        source_path = file_path.as_posix()  # 把路径统一转换成 POSIX 风格（用 / 作为分隔符）的字符串
        rel_parts = file_path.relative_to(data_dir).parts
        category = rel_parts[0] if len(rel_parts) > 1 else "unknown"
        title = file_path.stem
        doc_id = f"doc_{text_hash(source_path)[:16]}"
        mtime = file_path.stat().st_mtime

        chunk_texts = split_text(raw_text, chunk_size=chunk_size, overlap=chunk_overlap)
        for chunk_idx, chunk_text in iter_chunk_pairs(chunk_texts):
            cid = stable_chunk_id(source_path, chunk_idx)
            chunks.append(
                Chunk(
                    doc_id=doc_id,
                    chunk_id=cid,
                    source_path=source_path,
                    title=title,
                    category=category,
                    text=chunk_text,
                    chunk_index=chunk_idx,
                    mtime=mtime,
                    chunk_hash=text_hash(chunk_text),
                )
            )
    return chunks
