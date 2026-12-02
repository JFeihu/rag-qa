# RAG 知识库问答（FastAPI + DeepSeek + pgvector）

> 一个"问我的文档"的后端服务：上传文档 → 分块入库 → 提问 → 检索相关片段 → 生成带**引用来源**的答案。
> 定位：**AI 应用项目**（区别于 [fastapi-starter](https://github.com/JFeihu/fastapi-starter) 那个全栈业务项目）。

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
├── main.py            # 工厂 + 路由挂载
├── api/v1/            # documents（上传/列表）、chat（问答）
├── core/              # config、llm（DeepSeek）、embedding（bge）、vector_store
├── db/                # base、models（documents/chunks）、session
├── schemas/           # 出入参
└── services/          # rag_service（检索+拼 prompt）、doc_service（分块入库）
scripts/               # check_llm、check_embedding、ingest、eval_rag
docs/                  # design.md、rag-eval.md
```

## 关键设计（写代码时逐条落实）

1. **生成与向量化分离**：LLM 走 API，embedding 走本地 —— 两个接口 `LLMClient` / `Embedder`
2. **embedding 是 CPU 同步计算**：必须用 `run_in_threadpool` 包住，否则阻塞事件循环
3. **引用来源**：chunk 存 `doc_id + offset`，答案里回填出处
4. **评估集**：20 条问题 + 标准答案要点，每条改动重跑，记录检索命中率
5. **测试不花钱**：LLM 与 embedding 全部 mock，`pytest` 0 次真实 API 调用

## 已知限制（面试主动说）

| 限制 | 说明 |
| --- | --- |
| 单机、无鉴权 | 本项目聚焦检索质量；权限体系见另一个项目 |
| 无重排（rerank） | 只有向量召回，rerank 是后续优化项 |
| 无多路召回 | 只有向量检索，没有 BM25 混合 |
| 无流式取消 | 客户端断开后服务端仍会生成完 |
