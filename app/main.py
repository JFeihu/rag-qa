"""应用入口：最小可跑的 FastAPI 骨架。

今天的任务只是"能起、能 /health"，业务代码（LLM / Embedder / RAG）在 core/ 和 services/ 里写。
"""

from __future__ import annotations

import logging
import time

from pathlib import Path
from contextlib import asynccontextmanager
from starlette.concurrency import run_in_threadpool
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.chat import router as chat_router
from app.core.config import settings
from app.core.embedding import get_embedder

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

    # create_app() 里，include_router 之后
    static_dir = Path(__file__).resolve().parents[1] / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir, html=True), name="static")

        @app.get("/", include_in_schema=False)
        async def index():
            return RedirectResponse("/static/chat.html")


    return app


app = create_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时把模型加载好：让"第一个用户"不用等 7 秒
    started = time.perf_counter()
    logger.info("预热 embedding 模型…")
    await run_in_threadpool(get_embedder)
    logger.info("预热完成，耗时 %.1fs", time.perf_counter() - started)
    yield
    logger.info("关闭")
