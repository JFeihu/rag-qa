"""
@Author: JH9
@Time: 2026/12/7
@Desc:
"""

from fastapi import APIRouter, Depends
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import rag_service


DBSession = Annotated[AsyncSession, Depends(get_db)]

router = APIRouter(prefix="/chat", tags=["问答"])


@router.post("", response_model=ChatResponse, summary="知识库问答")
async def ask(payload: ChatRequest, db: DBSession) -> ChatResponse:
    return await rag_service.answer(db, payload.question, top_k=payload.top_k)
