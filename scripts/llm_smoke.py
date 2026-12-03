"""
@Author: JH9
@Time: 2026/12/2
@Desc:
"""

import argparse
import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

from app.core.llm import llm_client

# 加载配置
load_dotenv()
MODEL = os.getenv("MODEL")

# 价格常量 (估算用，单位：元/千 token)
PRICE_INPUT = 0.001
PRICE_OUTPUT = 0.002
# 实例化异步客户端
client = AsyncOpenAI(api_key=os.getenv("DEEPSEEK_API_KEY"), base_url=os.getenv("DEEPSEEK_BASE_URL"))


# 打印用量和费用的辅助函数
def print_usage_and_cost(usage):
    if not usage:
        print("\n[未获取到用量信息]")
        return
    prompt_tokens = usage.prompt_tokens
    completion_tokens = usage.completion_tokens
    total_tokens = usage.total_tokens

    # 计算费用
    cost = (prompt_tokens / 1000 * PRICE_INPUT) + (completion_tokens / 1000 * PRICE_OUTPUT)
    print("\n--- 统计 ---")
    print(f"Tokens: 提示 {prompt_tokens} | 补全 {completion_tokens} | 总计 {total_tokens}")
    print(f"本次约 {cost:.4f} 元 (估算)")


# 历史管理
def trim_history(messages: list[dict], keep: int = 12) -> list[dict]:
    if len(messages) <= keep:
        return messages
    head = messages[:1] if messages and messages[0]["role"] == "system" else []
    return head + messages[-(keep - len(head)) :]


async def run_once(question):
    resp = await client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": question}],
        max_tokens=512,
    )
    print(resp.choices[0].message.content)
    print_usage_and_cost(resp.usage)


async def run_chat():
    print("进入交互模式 (输入 exit 退出)...")
    messages = []  # 核心：自己维护历史记录
    while True:
        user_input = input("\nYou:")
        if user_input.lower() == "exit":
            break
        messages.append({"role": "user", "content": user_input})
        # resp = await client.chat.completions.create(
        #     model=MODEL,
        #     messages=messages,
        #     max_tokens=512
        # )
        resp = await llm_client.chat(messages)
        # assistant = resp.choices[0].message.content
        print(f"AI: {resp}")

        # print_usage_and_cost(resp.usage)
        # print("上下文长度：", len(messages))
        # # 把 AI 的回答也加入历史记录，这样它才能记住上下文
        messages.append({"role": "assistant", "content": resp})
        messages = trim_history(messages)
        # if len(messages) > 10:
        #     messages = messages[:1] + messages[-9:] # 假设第 0 条是 system


async def run_stream(question: str):
    # 原模板调用大模型
    # resp = await client.chat.completions.create(
    #     model=MODEL,
    #     messages=[{"role": "user", "content": question}],
    #     stream=True, # 开启流式
    #     stream_options={"include_usage": True}, # 要求最后返回用量
    # )
    messages = [{"role": "user", "content": question}]

    resp = llm_client.stream(messages)   # 调用封装的类发送请求给大模型

    print("AI: ", end="", flush=True)
    # full_response = ""
    # usage = None
    async for chunk in resp:
        print(chunk, end=" ", flush=True)
    print()

    # async for chunk in resp:
    #     # 流式输出时，可能包含 usage 的单独 chunk
    #     if chunk.usage:
    #         usage = chunk.usage
    #         continue
    #
    #     content = chunk.choices[0].delta.content
    #     if content:
    #         print(content, end="", flush=True)
    #         full_response += content
    #
    # print()
    # print_usage_and_cost(usage)


# 主函数与参数解析
def main():
    parser = argparse.ArgumentParser(description="LLM Smoke Test CLI")

    # 互斥参数组：只能选一个
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", type=str, help="单轮对话")
    group.add_argument("--chat", action="store_true", help="多轮交互")
    group.add_argument("--stream", type=str, help="流式输出")

    args = parser.parse_args()
    if args.once:
        asyncio.run(run_once(args.once))
    elif args.chat:
        asyncio.run(run_chat())
    elif args.stream:
        asyncio.run(run_stream(args.stream))


if __name__ == "__main__":
    main()
