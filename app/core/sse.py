"""
    @Author: JH9
    @Time: 2026/12/8
    @Desc: 
"""
import json


def sse(event: str, data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata:{payload}\n\n"

