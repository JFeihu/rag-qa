# RAG 知识库问答（FastAPI + DeepSeek + pgvector）

![CI](https://github.com/JFeihu/rag-qa/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165+-009688?logo=fastapi&logoColor=white)
![pgvector](https://img.shields.io/badge/pgvector-0.8-4169E1)
![DeepSeek](https://img.shields.io/badge/LLM-DeepSeek-4D6BFE)
![tests](https://img.shields.io/badge/tests-15%20passed-brightgreen)
![eval](https://img.shields.io/badge/eval%20hit%40100%25-brightgreen)

> 一个"问我的文档"的后端服务：上传文档 → 分块入库 → 提问 → 检索相关片段 → 生成带**引用来源**的答案。
> 定位：**AI 应用项目**（区别于 [fastapi-starter](https://github.com/JFeihu/fastapi-starter) 那个全栈业务项目）。

## 截图

| 问答：流式输出 + 引用来源 + 耗时统计 | 语料外：正确拒答，不编造 |
| --- | --- |
| ![demo](docs/images/chat-demo.png) | ![refuse](docs/images/chat-refuse.png) |

## 效果（20 条评估集实测）

| 版本 | 改动 | 检索命中率 | 答案可用率 | 拒答率 | 平均延迟 |
| --- | --- | --- | --- | --- | --- |
| v1 | 基线（chunk=400 / k=4） | 86.7% | **86.7%** | 100% | 1459 ms |
| v2 | chunk=300 | 86.7% | 66.7%（↓20 点） | 100% | 1266 ms |
| v3 | k=6 | **93.3%** | 80.0% | 100% | 1611 ms |
| **v4** | v1 + Markdown 清洗 | **100%** | 80.0% | 100% | **1352 ms** |

**结论**：块变小会切断语义（答案掉 20 点）；k 变大能提高检索覆盖但引入噪音（答案降 6.7 点）；
最终选 **chunk=400 / overlap=40 / top_k=4 / 阈值 0.5**。完整数据与失败分析见 [docs/rag-eval.md](docs/rag-eval.md)。

## 技术栈

| 层 | 选型 | 说明 |
| --- | --- | --- |
| Web | FastAPI 0.165+（ASGI） | 异步接口 |
| 生成（LLM） | DeepSeek `deepseek-chat`（OpenAI SDK 兼容） | 只做生成，**没有 embedding 接口** |
| 向量化 | 本地 `BAAI/bge-small-zh-v1.5`（sentence-transformers） | **512 维**，CPU 约 26.9 ms/条 |

| 向量库 | PostgreSQL 16 + **pgvector** | `pgvector/pgvector:pg16` 镜像 |
| 迁移 | Alembic | `CREATE EXTENSION vector` + HNSW 索引 |
| 测试 | pytest + httpx（LLM / embedding 全 mock） | CI 不花 API 费用 |

## 快速开始

```powershell
# 1. 起数据库（带 vector 扩展）
docker compose up -d db

# 2. 装依赖
uv sync

# 3. 配置（复制后填 DEEPSEEK_API_KEY）
Copy-Item .env.example .env

# 4. 验证两个依赖是否就绪
uv run python scripts/check_llm.py          # chat 能不能通
uv run python scripts/check_embedding.py    # 本地模型：应输出 512 维

# 5. 起服务
uv run uvicorn app.main:app --reload
# http://127.0.0.1:8000/docs
```

## 目录结构

```
app/
├── main.py            # 工厂 + lifespan 预热 + 路由/静态页挂载
├── api/v1/            # chat（问答 / SSE 流式）
├── core/              # config、llm（DeepSeek）、embedding（bge）、sse
├── db/                # base、models（documents/chunks）、session
├── schemas/           # 出入参
└── services/          # chunking、retrieval（向量检索）、rag_service（拼 prompt）
scripts/               # check_llm、check_embedding、ingest、eval_rag、try_stream
eval/                  # qa.jsonl（20 条评估集）
static/                # chat.html（演示页，手写 SSE 解析）
docs/                  # design.md、rag-eval.md
tests/                 # 15 个测试（纯逻辑 + mock API + SSE 顺序断言）
```

## 测试与 CI

```bash
uv run pytest -q          # 15 passed，约 1.5s
uv run ruff check app scripts
```

测试做到三个「不」：**不连数据库、不调 LLM、不加载 embedding 模型**——用 `dependency_overrides` 换掉 DB 依赖、
用 `monkeypatch` 换掉检索与生成。所以断网也能跑、零 API 成本，CI 才敢每次 push 都跑。

其中一条断言锁住了协议约定：`body.index("event: sources") < body.index("event: token")` ——
**引用必须比答案先到**，谁改了顺序测试立刻红。

## 关键设计（写代码时逐条落实）

1. **生成与向量化分离**：LLM 走 API，embedding 走本地 —— 两个接口 `LLMClient` / `Embedder`
2. **embedding 是 CPU 同步计算**：必须用 `run_in_threadpool` 包住，否则阻塞事件循环
3. **引用来源**：prompt 里 `<doc id=N>` 与 `sources[N-1]` 用同一次 enumerate 生成，保证能对回原文
4. **评估集**：20 题（15 内 + 5 外），每次改动重跑，记录检索命中率/答案可用率/拒答率
5. **测试不花钱**：LLM 与 embedding 全部 mock，`pytest` 0 次真实 API 调用
6. **启动预热**：embedding 模型在 lifespan 里加载（7s），不让第一个用户承担冷启动
7. **流式健壮性**：`X-Accel-Buffering: no` 关代理缓冲；`request.is_disconnected()` 断开即停，不白花钱

## 已知限制（面试主动说）

| 限制 | 说明 |
| --- | --- |
| 单机、无鉴权 | 本项目聚焦检索质量；权限体系见另一个项目 |
| 无重排（rerank） | 只有向量召回，rerank 是后续优化项 |
| 无多路召回 | 只有向量检索，没有 BM25 混合 |
| 阈值分不开语料内外 | 实测内 0.23~0.45 / 外 0.39~0.49 重叠，靠 prompt 约束补第二道防线 |
| 20 条评估集 | 只看趋势，没有统计显著性；要更准需人工标注 + 语义评分 |
