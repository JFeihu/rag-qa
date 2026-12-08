"""
@Author: JH9
@Time: 2026/12/7
@Desc:
"""

import time
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.llm import llm_client, logger
from app.core.sse import sse
from app.schemas.chat import ChatResponse, SourceItem
from app.services.retrieval import search

NO_ANSWER = "资料中未提及相关内容。"

SYSTEM_PROMPT = """你是知识库问答助手。只能依据用户提供的 <doc> 资料回答。

规则：
1. 资料不足以回答时，直接回复「资料中未提及」，不要编造。
2. 每个结论后面用 [编号] 标注来源，编号必须是资料里出现过的。
3. 用中文回答，简洁准确。"""


def build_user_prompt(hits, question) -> str:
    """把检索到的文档切片拼成带标签的字符串"""
    # 把 hits 拼成 <doc> 块 + 问题。
    # 用换行符把它们连起来
    docs = "\n\n".join(
        f'<doc id="{i + 1}" doc="{h.title}" chunk="{h.ordinal}">\n{h.content}\n</doc>'
        for i, h in enumerate(hits)
    )
    # 完整的 Prompt 拼接逻辑
    final_prompt = f"""{docs}
问题：{question}
"""
    return final_prompt


async def answer(
    db: AsyncSession, question: str, top_k: int = 4, max_distance: float = 0.5
) -> ChatResponse:
    hits = await search(db, question, top_k=top_k, max_distance=max_distance)

    # 检索兜底：一条都没命中 → 不调模型（省钱 + 不胡说）
    if not hits:
        return ChatResponse(answer=NO_ANSWER, sources=[])

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(hits, question)},
    ]
    reply = await llm_client.chat(messages, temperature=0.2)

    sources = [
        SourceItem(
            index=i + 1,
            doc_title=h.title,
            ordinal=h.ordinal,
            distance=round(h.distance, 4),
            preview=h.content[:80],
        )
        for i, h in enumerate(hits)
    ]

    return ChatResponse(answer=reply, sources=sources)


async def answer_stream(
    db: AsyncSession, question: str, top_k: int = 4, max_distance: float = 0.5
) -> AsyncIterator[str]:
    started = time.perf_counter()
    try:
        hits = await search(db, question, top_k, max_distance)

        sources = [
            SourceItem(
                index=i + 1,
                doc_title=h.title,
                ordinal=h.ordinal,
                distance=round(h.distance, 4),
                preview=h.content[:80],
            ).model_dump()
            for i, h in enumerate(hits)
        ]

        # 索引为空：直接返回，不调模型
        if not hits:
            yield sse(
                "done",
                {
                    "answer": NO_ANSWER,
                    "sources": [],
                    "latency_ms": round((time.perf_counter() - started) * 1000),
                },
            )
            return

        # 引发先用
        yield sse("sources", {"sources": sources})

        # 逐字转发
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(hits, question)},
        ]
        async for piece in llm_client.stream(messages, temperature=0.2):
            yield sse("token", {"text": piece})

        # 收尾
        yield sse("done", {"latency_ms": round((time.perf_counter() - started) * 1000)})

    except Exception as exc:
        logger.exception("answer_stream failed")
        yield sse("error", {"message": f"{type(exc).__name__}：{exc}"})
