# DBD RAG v1 项目亮点

帮我画出我的RAG系统的architecture
- 需要完整的从用户Query来到返回最终回答的的整个流程
- retrive过程BM25，Embedding，Rerank之间的组合
- Embeding向量使用chromadb进行持久化存储
- Recall+MRR@K进行评估

## 1. 混合检索（Hybrid Retrieval）

同时使用 BM25 关键词检索和向量语义检索两路召回，互补各自的短板：

- **BM25**：对精确词命中（技能名、角色名）敏感，稳定可靠
- **向量检索**：理解语义，能处理"没有共同词但意思相近"的查询
- 两路合并后候选池质量优于任何单一方式

## 2. RRF 融合（Reciprocal Rank Fusion）

合并两路召回结果时使用 RRF 而非直接相加分数：

```
RRF score = 1/(k + bm25_rank) + 1/(k + vector_rank)
```

- BM25 分数（量纲大，典型值 2~12）和向量分数（0~1）直接相加会导致 BM25 主导
- RRF 只用排名不用原始分数，彻底解决量纲不一致问题
- 同时被两路命中的 chunk 天然得分更高，符合直觉


## 3. 可插拔 Provider 架构

`Embedder` 和 `Reranker` 均采用抽象基类设计，业务代码不感知具体实现：

- 只改 `.env` 配置即可在 OpenAI API 和本地模型之间切换
- 无需改动任何业务调用代码
- 便于对比不同模型的效果

## 4. Cross-Encoder Reranker

重排序使用本地 BGE Cross-Encoder 而非 Bi-Encoder 方式：

- **Bi-Encoder**：query 和 document 分别编码成向量再比较，信息没有交互
- **Cross-Encoder**：将 (query, document) 拼接后整体过模型，self-attention 充分捕捉两者之间的词级别交互，精度显著更高
- 使用 sigmoid 将 logit 映射到 [0, 1] 的相关性分数

## 5. 增量索引更新

通过 `manifest.json` 追踪每个 chunk 的 `chunk_hash` 和 `mtime`：

- 只重新 embed 内容真正变化的 chunk，跳过未变更的部分
- 避免每次全量重建浪费 API 调用和时间
- `chunk_id` 基于 `SHA1(source_path::index)` 生成，保证跨构建稳定不变

## 6. 中文专项优化

- 使用 `jieba` 对中文文本分词，BM25 索引和查询均基于词而非字
- 使用 `lru_cache` 缓存分词结果，避免相同文本重复分词
- 默认 embedding 模型选用中文优化的 `BAAI/bge-small-zh-v1.5`

## 7. 量化评估体系

内置 `Recall@K` 和 `MRR@K` 两个指标：

- **Recall@K**：top-K 结果中是否包含正确来源（有无问题）
- **MRR@K**：正确结果排在第几名（好不好的问题），排名越靠前得分越高
- 支持按文件路径（`expected_source_contains`）或精确 chunk ID（`expected_chunk_id`）两种标注方式

## 8. CLI + FastAPI 双入口

两个入口共享同一个 `HybridRAGPipeline`，行为完全一致：

- CLI 适合本地调试、批量评估、脚本化调用
- FastAPI 提供 `/query`、`/rebuild-index`、`/health` 三个端点，适合服务化部署
- 业务逻辑集中在 pipeline 层，入口层零逻辑

---

## 简历 Project 条目

**DBD Hybrid RAG System** | Python · ChromaDB · BM25 · HuggingFace Transformers · FastAPI

针对《黎明杀机》游戏知识库构建的中文领域问答系统，实现从文档摄入到答案生成的完整 RAG 链路，并提供 CLI 与 FastAPI 双入口。

- **混合检索**：并行运行 BM25（`rank_bm25`）与 ChromaDB 向量检索两路召回（各 top-20），分别覆盖精确关键词匹配与语义相似度，候选池质量优于任意单路
- **RRF 融合**：采用 Reciprocal Rank Fusion（`score = Σ 1/(k + rank_i)`）合并两路结果，以排名代替原始分值彻底解决 BM25（量纲 2~12）与向量分数（0~1）的量纲不一致问题，被双路命中的 chunk 天然得分更高
- **Cross-Encoder Rerank**：使用 `BAAI/bge-reranker-base` 将 (query, chunk) 拼接后整体过 Transformer，利用 self-attention 捕捉词级交互，精度显著优于 Bi-Encoder 余弦相似度方案；logit 经 sigmoid 映射到 [0,1] 相关性分数后截取 top-5
- **中文分词优化**：集成 `jieba` 对中文文本分词，BM25 索引和查询均基于词粒度；以 `lru_cache` 缓存高频分词结果，避免重复计算
- **增量索引**：以 `SHA1(source_path::index)` 生成稳定 `chunk_id`，结合 `manifest.json` 记录每个 chunk 的 `mtime + content_hash`，仅对内容变更的 chunk 重新 embed，减少冗余 API 调用
- **量化评估**：内置 `Recall@K` 与 `MRR@K` 评估框架，支持按文件路径或精确 chunk ID 标注，可对 BM25-only / Vector-only / Hybrid+Rerank 三组方案进行对比实验
