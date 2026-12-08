"""
@Author: JH9
@Time: 2026/12/2
@Desc: LLM 协议封装：只管请求/响应，不管交互与历史。
"""

import logging
import os
from collections.abc import AsyncIterator

from dotenv import load_dotenv
from openai import AsyncOpenAI

from app.core.config import settings

load_dotenv()
logger = logging.getLogger(__name__)

# client = AsyncOpenAI(
#     api_key=os.getenv('DEEPSEEK_API_KEY'),
#     base_url=os.getenv('DEEPSEEK_BASE_URL'),
# )


class LLMClient:
    def __init__(self) -> None:
        self.client = AsyncOpenAI(
            api_key=os.getenv("DEEPSEEK_API_KEY"),
            base_url=os.getenv("DEEPSEEK_BASE_URL"),
            timeout=settings.llm_timeout,
            max_retries=settings.llm_max_retries,
        )
        self.model = os.getenv("MODEL") or settings.llm_model

    async def chat(self, messages: list[dict], **overrides) -> str:
        """只负责请求和返回，不负责输入输出"""
        # 发送请求给大模型
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=overrides.pop("max_tokens", settings.llm_max_tokens),
            **overrides,
        )
        logger.info(f"llm chat tokens={resp.usage.total_tokens}")
        assistant_reply = resp.choices[0].message.content

        return assistant_reply

    async def stream(self, messages: list[dict], **overrides) -> AsyncIterator[str]:
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            stream=True,  # 开启流式
            stream_options={"include_usage": True},  # 要求最后返回用量
            **overrides,
        )
        async for chunk in resp:
            # 流式输出时，可能包含 usage 的单独 chunk
            if chunk.usage:  # 只带用量的最后一块
                logger.info(f"llm stream tokens={chunk.usage.total_tokens}")
                continue
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


llm_client = LLMClient()
