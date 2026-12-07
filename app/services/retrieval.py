"""
@Author: JH9
@Time: 2026/12/7
@Desc:
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.embedding import get_embedder
from app.db.models import Chunk, Document


@dataclass
class Hit:
    chunk_id: int
    document_id: int
    title: str  # 文档标题（join 出来，引用要用）
    ordinal: int
    content: str
    distance: float


async def search(
    db: AsyncSession, query: str, top_k: int = 4, max_distance: float = 0.5
) -> list[Hit]:
    # query 向量化（同步 CPU -> 线程池）
    qvec = await run_in_threadpool(get_embedder().encode_one, query)

    # 向量索引（带 join 拿文档标题）
    stmt = (
        select(Chunk, Document.title, Chunk.embedding.cosine_distance(qvec).label("distance"))
        .join(Document, Document.id == Chunk.document_id)
        .order_by("distance")
        .limit(top_k)
    )
    rows = (await db.execute(stmt)).all()

    # 过滤阈值
    return [
        Hit(chunk.id, chunk.document_id, title, chunk.ordinal, chunk.content, dist)
        for chunk, title, dist in rows
        if dist <= max_distance
    ]
