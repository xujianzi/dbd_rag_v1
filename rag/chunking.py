from __future__ import annotations

import hashlib
from typing import Iterable


def normalize_text(text: str) -> str:
    """
    标准化文本，删除首尾空格、空行，并对每一行进行.strip()操作。
    """
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def split_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be > 0")
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    normalized = normalize_text(text)
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    step = chunk_size - overlap
    while start < len(normalized):
        end = min(start + chunk_size, len(normalized))
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(normalized):
            break
        start += step
    return chunks


def stable_chunk_id(source_path: str, chunk_index: int) -> str:
    base = f"{source_path}::{chunk_index}"
    digest = hashlib.sha1(base.encode("utf-8")).hexdigest()[:16] # 进行hash索引
    return f"chunk_{digest}"


def text_hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest() # 文本hash,判断是否发生变化


def iter_chunk_pairs(chunks: Iterable[str]) -> list[tuple[int, str]]:
    return [(idx, chunk) for idx, chunk in enumerate(chunks)]
