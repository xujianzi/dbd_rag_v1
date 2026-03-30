from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rag.pipeline import HybridRAGPipeline


def _enable_utf8_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def run_build_index(args: argparse.Namespace) -> None:
    pipe = HybridRAGPipeline()
    stat = pipe.build_index(incremental=not args.full)
    print(json.dumps({"status": "ok", "detail": stat}, ensure_ascii=False, indent=2))


def run_query(args: argparse.Namespace) -> None:
    pipe = HybridRAGPipeline()
    result = pipe.query(args.q, top_k=args.top_k)
    print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))


def _mrr(rank: int | None) -> float:
    if rank is None:
        return 0.0
    return 1.0 / rank


def eval_rows(pipe: HybridRAGPipeline, rows: list[dict], k: int) -> dict:
    hit_at_k = 0
    mrr_total = 0.0

    for row in rows:
        query = row["query"]
        expected_source_contains = row.get("expected_source_contains")
        expected_chunk_id = row.get("expected_chunk_id")
        result = pipe.query(query, top_k=k)
        rank = None
        for idx, citation in enumerate(result.citations, start=1):
            ok = False
            if expected_chunk_id and citation.chunk_id == expected_chunk_id:
                ok = True
            if expected_source_contains and expected_source_contains in citation.source_path:
                ok = True
            if ok:
                rank = idx
                break

        if rank is not None and rank <= k:
            hit_at_k += 1
        mrr_total += _mrr(rank)

    total = max(1, len(rows))
    return {
        f"Recall@{k}": round(hit_at_k / total, 4),
        f"MRR@{k}": round(mrr_total / total, 4),
        "size": len(rows),
    }


def run_eval(args: argparse.Namespace) -> None:
    pipe = HybridRAGPipeline()
    rows = [
        json.loads(line)
        for line in Path(args.dataset).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    print(json.dumps(eval_rows(pipe, rows, args.top_k), ensure_ascii=False, indent=2))


def run_direct() -> None:
    """直接运行入口，无需命令行参数，在这里写死要执行的操作。"""
    _enable_utf8_stdout()
    pipe = HybridRAGPipeline()

    # ── 构建索引 ──────────────────────────────────────────────
    # stat = pipe.build_index(incremental=True)
    # print(json.dumps({"status": "ok", "detail": stat}, ensure_ascii=False, indent=2))

    # ── 单条查询 ──────────────────────────────────────────────
    # result = pipe.query("冲刺爆发是什么效果", top_k=5)
    # print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))

    # ── 批量评估 ──────────────────────────────────────────────
    # rows = [
    #     {"query": "陷阱杀手有哪些专属技能", "expected_source_contains": "陷阱杀手"},
    #     {"query": "冲刺爆发是什么效果",     "expected_source_contains": "mechanics"},
    # ]
    current_dir = Path(__file__).parent
    rows = [
        json.loads(line)
        for line in (current_dir / "eval_samples.jsonl").read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    metrics = eval_rows(pipe, rows, k=5)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run_direct()
