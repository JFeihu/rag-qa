"""
@Author: JH9
@Time: 2026/12/7
@Desc:
"""
import logging

from fastapi import APIRouter, Depends
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request
from starlette.responses import StreamingResponse

from app.db.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import rag_service


logger = logging.getLogger(__name__)


DBSession = Annotated[AsyncSession, Depends(get_db)]

router = APIRouter(prefix="/chat", tags=["问答"])


@router.post("", response_model=ChatResponse, summary="知识库问答")
async def ask(payload: ChatRequest, db: DBSession) -> ChatResponse:
    return await rag_service.answer(db, payload.question, top_k=payload.top_k)


@router.post("/stream", summary="知识库问答（SSE 流式）")
async def ask_stream(payload: ChatRequest, db:DBSession, request:Request):
    async def event_stream():
        async for chunk in rag_service.answer_stream(
                db, payload.question, top_k=payload.top_k
        ):
            if await request.is_disconnected():
                logger.info("client disconnected, stop generating")
                break
            yield chunk

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 关掉 Nginx 缓冲
        },
    )
