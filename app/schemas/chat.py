"""
@Author: JH9
@Time: 2026/12/7
@Desc:
"""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500, description="用户问题")
    top_k: int = Field(default=4, ge=1, le=10, description="检索多少块")


class SourceItem(BaseModel):
    index: int  # 1 开始，对应答案里的 [1]
    doc_title: str
    ordinal: int  # 第几块
    distance: float  # 余弦距离，越小越相关
    preview: str  # 前 80 字，前端展示用


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceItem] = Field(default_factory=list)
