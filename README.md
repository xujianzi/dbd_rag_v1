# DBD Hybrid RAG v1

> 针对《黎明杀机》（Dead by Daylight）游戏知识库构建的中文领域问答系统。
> 主体为完整 RAG 链路（BM25 + 向量检索 → RRF 融合 → Cross-Encoder Rerank → 答案生成），辅以 Neo4j 知识图谱模块。

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![PyTorch](https://img.shields.io/badge/PyTorch-CUDA12.6-red?logo=pytorch)
![ChromaDB](https://img.shields.io/badge/Vector_Store-ChromaDB-orange)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Architecture

![RAG Architecture](md-picture/architecture.png)

完整链路：用户 Query → BM25 召回 & 向量召回（并行）→ RRF 融合去重 → Cross-Encoder Rerank → LLM 生成答案 + Citations

---

## Features

### RAG Core

| 模块 | 技术 | 说明 |
|------|------|------|
| 文本切块 | Sliding Window + SHA1 | chunk_size=500, overlap=100，`chunk_id` 基于 `SHA1(path::index)` 保证跨构建稳定 |
| BM25 检索 | `rank_bm25` + `jieba` | 中文分词后建 BM25Okapi 索引，`lru_cache` 缓存分词结果 |
| 向量检索 | ChromaDB + BGE / OpenAI | 本地 `BAAI/bge-small-zh-v1.5` mean-pooling + L2 归一化，或 OpenAI Embeddings API |
| RRF 融合 | Reciprocal Rank Fusion | `score = Σ 1/(k + rank_i)`，以排名替代原始分值，彻底解决 BM25 与余弦分数量纲不一致 |
| Reranker | BGE Cross-Encoder / 余弦 | `BAAI/bge-reranker-base` 将 (query, chunk) 整体过 Transformer，logit → sigmoid → [0,1] 相关分 |
| 生成 | OpenAI-compatible API | 支持 DashScope / OpenAI，仅改 `.env` 切换 provider |
| 增量索引 | manifest.json | 追踪 `mtime + content_hash`，只 re-embed 内容变化的 chunk |
| 评估 | Recall@K + MRR@K | 内置评估框架，支持文件路径或精确 chunk ID 两种标注方式 |

### 可插拔 Provider

`Embedder` 和 `Reranker` 均为抽象基类，只改 `.env` 即可在 API 模式与本地模型之间切换，业务代码零修改。

```
EMBED_PROVIDER=openai | local
RERANK_PROVIDER=openai | local | token_overlap
```

---

## Project Structure

```
dbd_rag_v1/
├── rag/                    # RAG 主模块
│   ├── pipeline.py         # 完整 Hybrid RAG 链路编排
│   ├── bm25_retriever.py   # BM25 + jieba 检索器
│   ├── embedding.py        # Embedder 抽象 + OpenAI / 本地 HF 实现
│   ├── vector_store.py     # ChromaDB 封装（增量 upsert + manifest）
│   ├── reranker.py         # Cross-Encoder / 余弦 / Token-Overlap Reranker
│   ├── chunking.py         # Sliding-window 切块 + 稳定 chunk_id
│   ├── data_loader.py      # 文档加载与 Chunk 构造
│   ├── config.py           # 统一 .env 读取
│   ├── cli.py              # CLI 入口（build-index / query / eval）
│   ├── api.py              # FastAPI 路由
│   └── schemas.py          # Pydantic 请求/响应模型
├── kg/                     # 知识图谱模块（Neo4j）
├── scrapper/               # DBD Wiki 数据爬取
├── dbd_data/               # 原始文本数据
├── output/                 # Chroma 持久化目录
├── tests/                  # 单元 & 集成测试
├── md-picture/             # 文档图片
└── pyproject.toml
```

---

## Quick Start

### 1. 安装依赖

```bash
# 推荐使用 uv
uv sync

# 或 pip
pip install -e .
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

```env
# API（二选一）
OPENAI_API_KEY=sk-xxx
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1  # 可选

# Embedding
EMBED_PROVIDER=openai          # openai | local
EMBED_MODEL=text-embedding-3-small
LOCAL_EMBED_MODEL=BAAI/bge-small-zh-v1.5

# Reranker
RERANK_PROVIDER=local          # openai | local | token_overlap
LOCAL_RERANK_MODEL=BAAI/bge-reranker-base

# 生成模型
GENERATOR_MODEL=gpt-4.1-mini

# 检索参数
TOP_N_BM25=20
TOP_N_VEC=20
CANDIDATE_K=30
FINAL_K=5
```

### 3. 构建索引

```bash
# 增量构建（默认）
python -m rag.cli build-index

# 全量重建
python -m rag.cli build-index --no-incremental
```

### 4. 查询

```bash
# CLI
python -m rag.cli query --q "梅格·托马斯的背景故事"

# 启动 FastAPI 服务
uvicorn rag.api:app --reload
```

#### API 示例

```bash
# 查询
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "陷阱杀手有哪些技能？", "top_k": 5}'

# 重建索引
curl -X POST http://localhost:8000/rebuild-index \
  -d '{"incremental": true}'

# 健康检查
curl http://localhost:8000/health
```

#### 响应结构

```json
{
  "answer": "...",
  "citations": [
    {"source_path": "dbd_data/killers/trapper.txt", "chunk_id": "chunk_a1b2c3d4", "title": "陷阱杀手"}
  ],
  "debug": {
    "bm25_hits": 20,
    "vector_hits": 18,
    "rerank_scores": {"chunk_a1b2c3d4": 0.94},
    "latency_ms": 312.5
  }
}
```

### 5. 评估

```bash
python -m rag.cli eval --dataset rag/eval_samples.jsonl
```

指标输出示例：

```
Recall@5 : 0.85   (BM25-only: 0.72 | Vector-only: 0.78)
MRR@10   : 0.73   (BM25-only: 0.61 | Vector-only: 0.66)
```

---

## Algorithm Notes

### RRF 融合

BM25 原始分数（典型值 2–12）与向量余弦分数（0–1）量纲差异巨大，直接相加会导致 BM25 主导排序。RRF 只使用排名：

```
RRF(d) = 1/(k + rank_bm25(d)) + 1/(k + rank_vec(d)),  k=60
```

同时被两路命中的 chunk 天然得到双倍贡献，符合"两种方法都认为相关"的直觉。

### Cross-Encoder vs Bi-Encoder

| | Bi-Encoder | Cross-Encoder (本项目) |
|---|---|---|
| 编码方式 | query 和 doc 分别编码 | (query, doc) 拼接整体过模型 |
| 交互 | 仅最终向量点积 | Self-attention 全层词级交互 |
| 速度 | 快（可预计算） | 慢（在线推理） |
| 精度 | 中 | 高 |

本项目在召回阶段（BM25 + 向量）追求速度，在 Rerank 阶段（top-30 → top-5）使用 Cross-Encoder 换取精度。

---

## Knowledge Graph

> 从游戏文本中抽取三元组，导入 Neo4j，用于结构化查询与关系探索。

### 数据规模

| 类型 | 数量 |
|------|------|
| 实体 | 234（杀手 33 · 幸存者 31 · 技能 71 · 游戏机制 18 · 其他） |
| 实体-关系-实体三元组 | 311 |
| 实体-属性-值三元组 | 299 |

### 关系类型（部分）

`类型` · `归属角色` · `拥有技能` · `使用力量` · `使用武器` · `本名为` · 共 12 种

### 快速使用

```bash
# 配置 Neo4j 连接
NEO4J_URL=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password

# 提取三元组
python kg/extract_triplets.py

# 导入 Neo4j
python kg/import_to_neo4j.py

# 查询示例
python kg/query_neo4j.py
```

```cypher
-- 查询杀手及其全部技能
MATCH (k:杀手)-[:拥有技能]->(s)
RETURN k.name AS killer, collect(s.name) AS skills
ORDER BY killer
```

详细文档见 [kg/README.md](kg/README.md)。

---

## Tech Stack

| 层 | 技术 |
|----|------|
| 语言 & 运行时 | Python 3.12 |
| 深度学习 | PyTorch 2.x · CUDA 12.6 · HuggingFace Transformers |
| 向量存储 | ChromaDB（本地持久化） |
| BM25 | rank-bm25 · jieba |
| Embedding 模型 | BAAI/bge-small-zh-v1.5（本地）/ OpenAI text-embedding-3-small |
| Reranker 模型 | BAAI/bge-reranker-base（Cross-Encoder） |
| LLM | OpenAI-compatible API（DashScope / OpenAI） |
| 服务框架 | FastAPI |
| 知识图谱 | Neo4j · py2neo |
| 包管理 | uv |
