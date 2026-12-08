"""SSE 流式问答的测试客户端（跨平台，不受 shell 引号影响）。

用法：
    uv run python -m scripts.try_stream "HAVING 和 WHERE 有什么区别"
    uv run python -m scripts.try_stream "今天天气怎么样"

它做的事：
    1. POST /api/v1/chat/stream（httpx 流式读）
    2. 按 SSE 协议解析 event / data
    3. 逐帧打印，并统计首帧延迟（TTFT）和总耗时
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time

import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

URL = "http://127.0.0.1:8000/api/v1/chat/stream"


def parse_block(block: str) -> tuple[str, str]:
    """把 "event: token\ndata: {...}" 拆成 (event, data)。"""
    event = "message"
    data_lines: list[str] = []
    for line in block.splitlines():
        if line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    return event, "\n".join(data_lines)


async def main() -> None:
    parser = argparse.ArgumentParser(description="测试 SSE 流式问答")
    parser.add_argument("question", help="要问的问题")
    parser.add_argument("--top-k", type=int, default=4)
    args = parser.parse_args()

    payload = {"question": args.question, "top_k": args.top_k}
    started = time.perf_counter()
    first_token_at: float | None = None
    text_parts: list[str] = []

    async with httpx.AsyncClient(timeout=60) as client:
        async with client.stream("POST", URL, json=payload) as resp:
            print(f"HTTP {resp.status_code} | content-type={resp.headers.get('content-type')}")
            if resp.status_code != 200:
                print((await resp.aread()).decode("utf-8", "replace"))
                return

            buffer = ""
            async for chunk in resp.aiter_text():
                buffer += chunk
                # SSE：空行分隔事件
                while "\n\n" in buffer:
                    block, buffer = buffer.split("\n\n", 1)
                    if not block.strip():
                        continue
                    event, data = parse_block(block)

                    if event == "sources":
                        items = json.loads(data).get("sources", [])
                        print(f"\n[引用] {len(items)} 条")
                        for s in items:
                            print(
                                f"  [{s['index']}] {s['doc_title']} #{s['ordinal']} "
                                f"距离 {s['distance']} | {s['preview'][:40]}"
                            )
                        print("\n[答案] ", end="", flush=True)

                    elif event == "token":
                        if first_token_at is None:
                            first_token_at = time.perf_counter() - started
                        piece = json.loads(data).get("text", "")
                        text_parts.append(piece)
                        print(piece, end="", flush=True)

                    elif event == "done":
                        info = json.loads(data)
                        print(f"\n\n[完成] {info}")

                    elif event == "error":
                        print(f"\n[错误] {data}")

    total = time.perf_counter() - started
    answer = "".join(text_parts)
    print("\n--- 统计 ---")
    print(f"答案长度: {len(answer)} 字")
    print(
        f"TTFT（首字延迟）: {first_token_at * 1000:.0f} ms"
        if first_token_at
        else "TTFT: 未收到 token"
    )
    print(f"总耗时: {total * 1000:.0f} ms")


if __name__ == "__main__":
    asyncio.run(main())
