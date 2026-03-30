from pathlib import Path
from rank_bm25 import BM25Okapi
from typing import List
import jieba
import numpy as np


class BM25Model:
    def __init__(self, data_dir: Path):
        self._load_docs(data_dir)
        self.bm25 = BM25Okapi(self.docs)

    def _load_docs(self, data_dir: Path):
        """
        加载文档，并建立:
        1. bm25 输入 docs
        2. index -> 文件名 / 原文 / 路径 的映射
        """
        self.file_names = set()
        self.docs = []
        self.doc_ids = []
        self.raw_texts = []

        for idx, file in enumerate(data_dir.rglob("*.txt")):
            f_name = file.stem.strip()
            text = file.read_text(encoding="utf-8")
            tokens_per_file = cached_lcut(text)

            self.file_names.add(f_name)
            self.docs.append(tokens_per_file)
            self.doc_ids.append((idx, f_name))
            self.raw_texts.append(text)

    def retrive(self, query: str, topk=10):
        query_tokens = cached_lcut(query)
        scores = self.bm25.get_scores(query_tokens)

        top_indices = np.argsort(scores)[::-1][:topk]

        results = []
        for i in top_indices:
            results.append(
                {
                    "score": float(scores[i]),
                    "doc_id": self.doc_ids[i],
                    "text": self.raw_texts[i],
                }
            )
        return results


def cached_lcut(text: str) -> List[str]:
    """
    jieba 分词缓存：同一段文本/同一 query 反复使用会快很多
    """
    return jieba.lcut(text)


if __name__ == "__main__":
    query = "冲刺爆发效果是什么"
    data_dir = Path("dbd_data")
    model = BM25Model(data_dir)
    rs = model.retrive(query)
    for i in rs:
        print(i["doc_id"])
        # print(i["text"])
