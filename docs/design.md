# 设计文档（骨架，随实现填充）

> 写这份文档的标准：**面试官问"为什么这么设计"时，你能翻到答案。**

## 1. 需求

- 用户上传文档（txt / md / pdf 之一，先做 txt/md）
- 系统分块、向量化、入库
- 用户提问 → 检索相关片段 → 生成答案，**答案带引用来源**
- 有评估手段：20 条问题，能对比"改动前后"的检索命中率

## 2. 数据模型（待实现）

```
documents   1 ──< chunks
```

| 表 | 关键字段 | 说明 |
| --- | --- | --- |
| `documents` | `id`、`title`、`source`、`created_at` | 一篇原始文档 |
| `chunks` | `id`、`document_id`、`content`、`embedding vector(512)`、`ordinal` | 分块 + 向量 + 在原文的位置 |

**索引**：`chunks.embedding` 用 HNSW（`vector_cosine_ops`）。

> 为什么 512 维：本地 bge-small-zh-v1.5 输出 512 维（实测）。

## 3. 接口（待实现）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/documents` | 上传/登记文档（分块入库） |
| GET | `/api/v1/documents` | 文档列表 |
| POST | `/api/v1/chat` | 提问，返回答案 + 引用 |
| POST | `/api/v1/chat/stream` | 流式问答（SSE） |

## 4. 关键取舍（待填：每条要 3 行，含"为什么不用另一种"）

### 4.1 为什么 embedding 用本地模型而不是 API

（DeepSeek 没有 embedding 接口；本地免费、离线、可解释。代价：CPU 占用、需要下载模型。）

### 4.2 为什么用 pgvector 而不是专用向量库（Chroma/Milvus/Qdrant）

（少一个组件；事务一致；数据量与 QPS 规模够用。代价：超大规模时不如专用库。）

### 4.3 分块策略为什么这么定

（固定长度 + 重叠；具体大小靠实验对比，见 `rag-eval.md`。）

### 4.4 为什么同步 embedding 要 `run_in_threadpool`

（26.9ms/条的 CPU 计算，直接放 async 函数里会阻塞事件循环。）

### 4.5 prompt 怎么拼、引用怎么保证真实

（把检索片段放 `<doc id="...">` 里，system 要求"只能用 doc 内容回答，否则说不知道"。）

## 5. 评估（待填）

见 [rag-eval.md](rag-eval.md)：20 条问题、命中率、答案可用率、改动前后对比。

## 6. 已知限制

| 限制 | 说明 |
| --- | --- |
| 无鉴权 | 聚焦检索质量 |
| 无 rerank | 只有向量召回 |
| 无混合检索 | 没有 BM25 |
| 无流式取消 | 客户端断开后仍生成完 |
