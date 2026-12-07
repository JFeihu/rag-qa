"""应用入口：最小可跑的 FastAPI 骨架。

今天的任务只是"能起、能 /health"，业务代码（LLM / Embedder / RAG）在 core/ 和 services/ 里写。
"""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app.api.v1.chat import router as chat_router
from app.core.config import settings

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="RAG 知识库问答：DeepSeek 生成 + 本地 bge 向量检索 + pgvector",
    )

    @app.get("/health", tags=["运维"], summary="健康检查")
    async def health() -> dict[str, str]:
        return {"status": "ok", "app": settings.app_name}

    app.include_router(chat_router, prefix="/api/v1")

    return app


app = create_app()
