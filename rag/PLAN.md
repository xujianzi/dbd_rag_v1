# RAG 模块从零构建计划

> 本文档面向"想自己动手实现这套 Hybrid RAG"的人，
> 按**依赖关系**排列构建顺序，并解释每一步的核心逻辑和设计动机。

---

## 一、为什么是这个顺序

RAG 管道由多个模块组成，模块之间存在数据依赖：

```
types.py          ← 所有模块共享的数据结构，必须最先写
config.py         ← 管理参数，其他模块从这里读配置
chunking.py       ← 文本处理，不依赖外部服务
data_loader.py    ← 依赖 chunking + types
bm25_retriever.py ← 依赖 types，需要已 chunk 好的文本
embedding.py      ← 独立的向量化抽象，只依赖外部 API/模型
vector_store.py   ← 依赖 embedding 的输出（向量）+ types
reranker.py       ← 依赖 types + bm25 的分词工具
pipeline.py       ← 调度上面所有模块，是系统的"大脑"
schemas.py        ← FastAPI 用的请求/响应模型
cli.py            ← 命令行入口，依赖 pipeline
api.py            ← HTTP 入口，依赖 pipeline + schemas
```

**原则：先写无外部依赖的纯数据/纯逻辑模块，再写有 IO 的模块，最后写入口层。**

---

## 二、逐步构建

---

### Step 1 — `types.py`：定义数据结构

**为什么先写它**：所有模块都要传递数据，如果数据结构不统一，后面改起来很痛苦。

**核心数据类型**：

```
Chunk                 代表从文件切出来的一段文本
│
├── doc_id            文件级 ID（用文件路径哈希生成）
├── chunk_id          块级 ID（稳定、可复现，用路径+索引哈希生成）
├── source_path       来源文件路径
├── title             文档标题
├── category          分类（killers/survivors/mechanics）
├── text              正文内容
├── chunk_index       在文档内的序号
├── mtime             文件修改时间（用于增量更新）
└── chunk_hash        内容哈希（用于判断内容是否变化）

RetrievalCandidate    代表检索返回的一个候选结果
│
├── (继承 Chunk 的核心字段)
├── bm25_score        BM25 给出的分数
├── vector_score      向量相似度分数
└── rerank_score      重排序后的分数
```

**设计要点**：使用 `@dataclass(slots=True)` 而不是 dict，原因是类型安全、访问更快、IDE 有补全。

---

### Step 2 — `config.py`：统一管理配置

**为什么早写它**：避免各模块里散落着硬编码参数，后期调参非常痛苦。

**做什么**：从 `.env` 文件和环境变量读取所有参数，提供一个 `RagConfig` dataclass。

```python
# 关键参数分组

# 路径
RAG_DATA_DIR         = dbd_data          # 原始文档目录
CHROMA_PERSIST_DIR   = output/chroma     # 向量库持久化目录

# 检索参数
TOP_N_BM25  = 20    # BM25 召回数量
TOP_N_VEC   = 20    # 向量召回数量
CANDIDATE_K = 30    # 合并后候选池大小
FINAL_K     = 5     # 最终送入 LLM 的 chunk 数

# 切块参数
CHUNK_SIZE    = 500
CHUNK_OVERLAP = 100

# Provider 开关（"openai" 或 "local"）
EMBED_PROVIDER  = openai
RERANK_PROVIDER = openai
```

**设计要点**：`RagConfig.from_env()` 是唯一的读取入口，业务代码不直接读 `os.environ`。

---

### Step 3 — `chunking.py`：文本切块

**为什么切块**：LLM 的上下文窗口有限，不能把整篇文章都塞进去；
同时，太小的块又缺乏足够上下文。切块是 RAG 精度的基础。

**三个核心函数**：

```
normalize_text(text)
└── 清理空白符，统一换行，避免噪音影响后续处理

split_text(text, chunk_size=500, overlap=100)
└── 滑动窗口切块
    step = chunk_size - overlap = 400
    每次移动 400 字，保留 100 字的重叠
    重叠的意义：防止关键信息恰好被切断

stable_chunk_id(source_path, chunk_index)
└── SHA1(source_path::index) → chunk_xxxxx
    同一文件同一位置，每次构建 ID 相同
    这是增量更新的基础（ID 不变才能对比新旧内容）

text_hash(text)
└── SHA1(text) → hex string
    用来判断 chunk 内容是否真的变了
```

**关键概念——为什么需要稳定 ID**：
如果每次重建索引 ID 都变，ChromaDB 就没法知道哪个是"旧的同一个块"，
只能全量删除重建，浪费时间和 API 调用次数。

---

### Step 4 — `data_loader.py`：加载原始文档

**做什么**：读取 `dbd_data/` 下所有 `.txt` 文件，输出 `list[Chunk]`。

**数据流**：

```
dbd_data/
├── killers/陷阱杀手.txt
├── survivors/...
└── mechanics/...

         ↓ 遍历目录

每个文件：
  1. 读取文本内容
  2. 提取 title（文件名去扩展名）
  3. 提取 category（父目录名）
  4. 计算 doc_id = SHA1(source_path)
  5. 获取 mtime（os.stat）
  6. 调用 split_text() 切块
  7. 每个文本块 → 生成 Chunk 对象

         ↓ 输出

list[Chunk]（全部文档的所有切块）
```

**设计要点**：`load_chunks()` 是纯函数，不依赖任何外部服务，可以单独测试。

---

### Step 5 — `bm25_retriever.py`：关键词检索

**什么是 BM25**：BM25 是一种经典的信息检索算法，基于词频（TF）和逆文档频率（IDF）打分。
简单理解：查询词在这个 chunk 里出现越多、在其他 chunk 里出现越少，分数越高。

**为什么需要 BM25**（而不只用向量检索）：
- 向量检索擅长语义匹配，但对精确词语（如技能名、人名）不够敏感
- BM25 对精确词语命中非常可靠
- 两者结合（Hybrid）比任何单一方式都好

**中文处理**：英文可以直接按空格分词，中文必须用 jieba 分词。
`cached_lcut()` 对分词结果做 LRU 缓存，避免相同文本重复分词。

**接口**：

```python
retriever = BM25Retriever(chunks)  # 初始化时建立索引
results = retriever.retrieve(query, top_n=20)
# 返回 list[RetrievalCandidate]，按 bm25_score 降序
```

---

### Step 6 — `embedding.py`：文本向量化

**什么是 Embedding**：把文本转换成高维向量（如 1536 维），
语义相近的文本在向量空间中距离近。

**抽象设计**：定义 `Embedder` 抽象基类，有两个实现：

```
Embedder (ABC)
├── embed_texts(texts) → list[list[float]]   # 批量
└── embed_query(query) → list[float]         # 单条（内部调用 embed_texts）

    ├── OpenAIEmbedder
    │   └── 调用 OpenAI Embeddings API
    │       模型：text-embedding-3-small（1536 维）
    │
    └── LocalHFEmbedder
        └── 本地加载 HuggingFace 模型
            模型：BAAI/bge-small-zh-v1.5（中文优化）
            使用 mean pooling + L2 归一化
```

**为什么要抽象**：业务代码只依赖 `Embedder` 接口，
通过 `EMBED_PROVIDER=local` 就能切换到本地模型，不改一行业务代码。

---

### Step 7 — `vector_store.py`：向量数据库

**做什么**：封装 ChromaDB，提供"存向量 + 查向量"的接口。

**ChromaDB 核心概念**：
- **Collection**：类似数据库的表，存放一组向量
- **upsert**：insert + update，ID 存在则更新，不存在则插入
- **query**：传入查询向量，返回最相似的 N 条

**增量更新逻辑**（核心设计）：

```
manifest.json  ← 记录上次构建时每个 chunk_id 的 mtime + chunk_hash

每次 build_index 时：
  1. 加载 manifest（上次状态）
  2. 计算当前所有 chunk 的状态
  3. 对比：
     - 旧有新无 → 从 ChromaDB 删除
     - 新有旧无 → 插入 ChromaDB
     - hash 或 mtime 不同 → 更新 ChromaDB
     - 完全一样 → 跳过（节省 API 调用）
  4. 保存新的 manifest
```

**查询时的分数转换**：ChromaDB 返回的是距离（越小越好），
转为分数：`score = 1 / (1 + distance)`，这样越相似分数越高。

---

### Step 8 — `reranker.py`：重排序

**为什么需要 Rerank**：
BM25 和向量检索各自召回 20 个，合并后有 30 个候选。
这 30 个候选是"粗选"，Reranker 做"精选"，用更精准的方式重新排序，
最终只取 top-5 送给 LLM。

**两个实现**：

```
OpenAIEmbeddingReranker
└── 将 query 和每个 candidate 都转成向量
    计算余弦相似度作为 rerank_score
    本质：用更多计算量换更准确的相关性判断
LocalBGEReranker
└── 计算 query 词集合与 candidate 词集合的BGE rerank socres
    使用本地下载的BGE模型

LocalTokenOverlapReranker
└── 计算 query 词集合与 candidate 词集合的交集比例
    作为 fallback（不需要 API，但精度较低）
```

**注意**：更好的方案是使用 Cross-Encoder 模型（如 `BAAI/bge-reranker`），
它把 (query, document) 作为整体输入，精度更高，是后续可以升级的方向。

---

### Step 9 — `pipeline.py`：总调度器

**这是整个系统的核心**，把所有模块串联起来。

**两个主要方法**：

```
build_index(incremental=True)
│
├── load_chunks()          → list[Chunk]
├── BM25Retriever(chunks)  → 建立 BM25 索引（内存中）
├── embedder.embed_texts() → list[list[float]]  ← 最耗时，调 API
└── vector_store.upsert_incremental()  → 写入 ChromaDB

query(query, top_k)
│
├── bm25.retrieve(query, top_n=20)       → list[RetrievalCandidate]
├── embedder.embed_query(query)          → list[float]
├── vector_store.query(vec, top_n=20)    → list[RetrievalCandidate]
│
├── merge_candidates(bm25_hits, vec_hits, candidate_k=30)
│   └── 按 chunk_id 去重，合并两路分数，按 bm25+vec 分数排序
│
├── reranker.rerank(query, merged)       → 按 rerank_score 重排
├── final_hits = reranked[:final_k]      → top-5
│
└── _generate_answer(query, final_hits)
    └── 拼接 5 个 chunk 为 context，调 LLM 生成答案
        返回 QueryResponse(answer, citations, debug)
```

**`merge_candidates` 的去重逻辑**：
同一个 chunk 可能同时被 BM25 和向量检索命中，
用 `dict[chunk_id → RetrievalCandidate]` 合并，使用RRF（Reciprocal Rank Fusion） score = 1/(k + rank)，rank 从 1 开始来合并分数。

---

### Step 10 — `schemas.py`：API 数据模型

**做什么**：用 Pydantic 定义 HTTP 请求和响应的数据结构，FastAPI 自动做验证。

```python
QueryRequest   → { query: str, top_k: int | None }
QueryResponse  → { answer: str, citations: [...], debug: {...} }
Citation       → { source_path: str, chunk_id: str, title: str }
```

**为什么单独一个文件**：CLI 和 FastAPI 都共用这些结构，
放在一起避免重复定义。

---

### Step 11 — `cli.py` 和 `api.py`：入口层

**cli.py** 提供三个命令：

```bash
python -m rag.cli build-index [--full]   # 构建/更新向量索引
python -m rag.cli query --q "..." [--top-k N]   # 单次查询，输出 JSON
python -m rag.cli eval --dataset samples.jsonl  # 批量评估，输出 Recall@K / MRR@K
```

  ---
  评估逻辑
 {"query": "你的问题", "expected_source_contains": "答案应该来自哪个文件", "expected_chunk_id": "可选，指定命中的 chunk_id"}  
  对每条 query，执行检索拿到 top-k 个 citations，然后按顺序找第一个命中的位置：

  citations = [chunk_B, chunk_A, chunk_C, chunk_D, chunk_E]  # top-5
  expected_source_contains = "陷阱杀手"

  第1名 chunk_B → source_path 不含"陷阱杀手" → 跳过
  第2名 chunk_A → source_path 含"陷阱杀手"   → 命中，rank=2

  然后计算两个指标：

  Recall@K：top-K 里有没有命中（有=1，没有=0），最后取平均
  rank=2 → rank <= 5 → hit = 1
  rank=None → 没命中 → hit = 0

  MRR@K（Mean Reciprocal Rank）：命中排名越靠前分数越高
  rank=1 → MRR贡献 = 1/1 = 1.0   # 第一名就命中，最好
  rank=2 → MRR贡献 = 1/2 = 0.5
  rank=5 → MRR贡献 = 1/5 = 0.2
  rank=None → MRR贡献 = 0.0       # 没命中

---
**api.py** 提供三个 HTTP 端点：

```
GET  /health          → 检查 ChromaDB 可用性，返回 chunk 数量
POST /query           → 接受 QueryRequest，返回 QueryResponse
POST /rebuild-index   → 触发增量索引重建
```

**设计要点**：两个入口都只调用 `HybridRAGPipeline`，不包含任何业务逻辑。
这保证了 CLI 和 API 的行为完全一致。

---

## 三、数据流总图

```
【离线：构建索引】

dbd_data/*.txt
      │
      ▼ data_loader.load_chunks()
list[Chunk]
      │
      ├──────────────────────────────────┐
      │                                  │
      ▼ BM25Retriever(chunks)            ▼ embedder.embed_texts()
BM25 倒排索引（内存）              list[list[float]]（向量）
                                         │
                                         ▼ vector_store.upsert_incremental()
                                   output/chroma/（持久化）
                                   manifest.json（增量记录）


【在线：响应查询】

用户 query
      │
      ├──────────────────────────────────┐
      │                                  │
      ▼                                  ▼
bm25.retrieve(query)          embedder.embed_query(query)
→ top-20 [候选]                         │
                                         ▼
                               vector_store.query(vec)
                               → top-20 [候选]
      │                                  │
      └──────────────┬───────────────────┘
                     │
                     ▼ merge_candidates()
               去重合并 → top-30 候选池
                     │
                     ▼ reranker.rerank()
               精排 → top-5
                     │
                     ▼ _generate_answer()
               context = 5 个 chunk 拼接
                     │
                     ▼ OpenAI GPT
               answer + citations + debug
```

---

## 四、构建顺序总结

| 顺序 | 文件 | 依赖 | 可测试时机 |
|------|------|------|-----------|
| 1 | `types.py` | 无 | 立即 |
| 2 | `config.py` | 无 | 立即 |
| 3 | `chunking.py` | 无 | 立即，写单元测试验证切块 + ID 稳定性 |
| 4 | `data_loader.py` | chunking, types | 有 dbd_data 后可测 |
| 5 | `bm25_retriever.py` | types（jieba） | 构建 BM25 后可单独测召回 |
| 6 | `embedding.py` | 无（依赖 API/模型） | 有 API Key 后可测 |
| 7 | `vector_store.py` | types, chromadb | 有 embedding 输出后可测 |
| 8 | `reranker.py` | types, bm25（分词） | 有 embedding 后可测 |
| 9 | `pipeline.py` | 全部上面 | 完整集成测试 |
| 10 | `schemas.py` | pydantic | 立即 |
| 11 | `cli.py` / `api.py` | pipeline, schemas | pipeline 完成后 |

---

## 五、关键设计决策

### 为什么 Hybrid（BM25 + 向量）而不是只用向量？

| 场景 | BM25 | 向量检索 |
|------|------|---------|
| 查询"陷阱杀手的技能" | ✅ 精确词命中 | ⚠️ 可能找到语义相近但不准确的 |
| 查询"增加受伤状态持续时间的技能有哪些" | ⚠️ 没有精确词 | ✅ 语义理解 |
| 组合效果 | **互补，各取所长** | |

### 为什么用 Abstract Base Class（抽象基类）？

`Embedder` 和 `Reranker` 都用了 ABC。目的：
- `pipeline.py` 只依赖抽象接口，不知道也不需要知道用的是 OpenAI 还是本地模型
- 切换 provider 只改 `.env`，不改任何业务代码
- 便于测试（可以注入 Mock 实现）

### 为什么要 manifest.json 做增量更新？

如果没有增量：每次 `build-index` 都要重新 embed 所有 chunk，
82 个文件可能产生几千个 chunk，全量 embed 需要大量 API 调用（费钱 + 慢）。

有了 manifest：只有内容真正变化的 chunk 才重新 embed，
平常改一个文件只需要重新处理那个文件的 chunk。

---

## 六、后续可以升级的方向

1. **Cross-Encoder Reranker**：用 `BAAI/bge-reranker-v2` 替换当前的余弦相似度 rerank，精度更高
2. **知识图谱增强**：`kg/` 模块已有 610 条三元组，可以做图查询增强（Graph-RAG）
3. **查询改写**：对用户 query 做扩写或分解，提高召回率
4. **评估集**：建立标准问答集，持续评估 Recall@5 和 MRR@10
5. **流式输出**：FastAPI 支持 SSE，可以让生成答案实时流式返回
