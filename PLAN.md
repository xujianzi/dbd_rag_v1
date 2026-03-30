## ChromaDB 版 Hybrid RAG 实施计划（在 `rag/` 下实现，CLI + FastAPI 同时提供）

### Summary
将现有 BM25 原型升级为完整链路：`BM25 + Chroma 向量召回 -> Rerank -> 生成答案`，并在 `rag/` 下同时提供 CLI 与 FastAPI 两种入口。  
首版以“先跑通、可评估、可切换 provider”为目标，模型走“API 优先 + 本地可替换”架构。

### Implementation Changes
1. 模块划分（全部放在 `rag/`）
1. `rag/data_loader.py`：读取 `dbd_data/**/*.txt`，输出标准 `Document/Chunk`（含 `doc_id, chunk_id, source_path, title, text`）。
1. `rag/chunking.py`：中文切块与 overlap；保证 chunk_id 稳定（可复现）。
1. `rag/bm25_retriever.py`：把现有 [bm25_rag.py](I:\LLM_proj\dbd_rag_v1\rag\bm25_rag.py) 重构为 chunk 级 BM25 检索器。
1. `rag/embedding.py`：`Embedder` 抽象 + `OpenAIEmbedder` + `LocalHFEmbedder`。
1. `rag/vector_store.py`：`ChromaVectorStore` 封装（collection 创建、upsert、query、metadata filter）。
1. `rag/reranker.py`：`Reranker` 抽象 + API rerank 实现 + 本地 cross-encoder 预留实现。
1. `rag/pipeline.py`：编排 Hybrid 召回、候选合并、rerank、context 组装与最终输出。
1. `rag/config.py`：统一读取 `.env` 与默认参数。
1. `rag/cli.py`：CLI 命令入口（build-index / query / eval）。
1. `rag/api.py`：FastAPI 路由（`/health`, `/query`, `/rebuild-index`）。
1. `rag/schemas.py`：请求/响应 Pydantic 模型（含 citations/debug 字段）。

2. ChromaDB 方案（替换向量库）
1. 新增依赖：`chromadb`（`pyproject.toml`）。
1. 持久化目录：`output/chroma/`；collection 默认 `dbd_chunks_v1`。
1. upsert 主键用 `chunk_id`；metadata 至少含：`source_path,title,doc_id,chunk_id,category`。
1. 查询返回 `ids + distances + documents + metadatas`，统一映射到检索候选结构。
1. 增量更新策略：以 `source_path + mtime + chunk_hash` 决定增删改（避免全量重建）。

3. Hybrid 检索与 rerank 细节
1. 召回阶段：
   - BM25 top_n（默认 20）
   - Chroma 向量 top_n（默认 20）
   - 合并去重得到 candidates（默认 30）
1. rerank 阶段：
   - 输入 `(query, chunk_text)` 列表
   - 输出 rerank_score 并截断 final_k（默认 5）
1. 生成阶段：
   - 拼接 final_k chunk 为上下文
   - 输出 `answer + citations + debug`
   - `citations` 必须包含 `source_path + chunk_id`。

4. CLI + FastAPI 对外接口
1. CLI
   - `python -m rag.cli build-index`
   - `python -m rag.cli query --q "..." --top-k 5`
   - `python -m rag.cli eval --dataset rag/eval_samples.jsonl`
1. FastAPI
   - `POST /query`：输入 query/top_k，返回 answer/citations/debug
   - `POST /rebuild-index`：触发全量或增量索引
   - `GET /health`：依赖与 collection 可用性检查

### Test Plan
1. 单元测试（`tests/rag/`）
1. 切块稳定性：同文本重复构建时 `chunk_id` 不变。
1. Chroma upsert/query 一致性：写入条数与查询命中 metadata 正确。
1. Hybrid merge 去重正确：同 chunk 多路召回仅保留一次。
1. rerank 排序确定性：固定输入下输出顺序稳定。

2. 集成测试
1. 用 20 条中文 DBD 问答样例评估三组：`BM25-only / Vector-only / Hybrid+Rerank`。
1. 指标：`Recall@5`, `MRR@10`，Hybrid+Rerank 至少一项优于 BM25-only。
1. `/query` 与 CLI `query` 在同配置下返回结构一致。

3. 冒烟与回归
1. 空索引、无匹配、超长 query、重复文档、含繁简混合文本均可稳定返回。
1. provider 从 API 切换本地时无需改业务调用，仅改配置。

### Public Interfaces / Config
1. 环境变量（新增）
1. `EMBED_PROVIDER=openai|local`
1. `RERANK_PROVIDER=openai|local`
1. `CHROMA_PERSIST_DIR=output/chroma`
1. `CHROMA_COLLECTION=dbd_chunks_v1`
1. `TOP_N_BM25=20`, `TOP_N_VEC=20`, `CANDIDATE_K=30`, `FINAL_K=5`
1. API key 变量（如 `OPENAI_API_KEY`）

2. API 响应结构（统一）
1. `answer: str`
1. `citations: [{source_path, chunk_id, title}]`
1. `debug: {bm25_hits, vector_hits, rerank_scores, latency_ms}`

### Assumptions
1. 继续保留并复用 BM25，采用 Hybrid 而非纯向量。
1. 首版同时实现 CLI 和 FastAPI，不做前端界面。
1. Chroma 使用本地持久化模式，不引入远程向量服务。
1. rerank 首版优先 API，保留本地模型适配接口用于后续切换。
