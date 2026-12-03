"""
    @Author: JH9
    @Time: 2026/12/2
    @Desc: 
"""
import asyncio
import os

from openai import AsyncOpenAI
from dotenv import load_dotenv

# 1. 加载配置
load_dotenv()

# 2. 实例化异步客户端
client = AsyncOpenAI(
    api_key=os.getenv('deepseek_api_key'),
    base_url=os.getenv('deepseek_base_url')
)

# 3. 必须放在 async def 函数里
async def main():

    resp = await client.chat.completions.create(
        model="deepseek-chat",
        messages=[{"role": "user", "content": "用一句话解释什么是缓存"}],
        max_tokens=512,
        temperature=0.7,
    )

    # 打印结果
    print(resp.choices[0].message.content)

if __name__== "__main__":
    asyncio.run(main())






