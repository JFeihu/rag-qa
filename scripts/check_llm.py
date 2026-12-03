import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL"),
)

r = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "说你好。"}],
    max_tokens=32
)
print("chat:", r.choices[0].message.content)
print("usage:", r.usage)

# 流式输出（streaming）
stream = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "写一段 200 字的自我介绍"}],
    stream=True,
    stream_options={"include_usage": True},
)
for chunk in stream:
    delta = chunk.choices[0].delta.content if chunk.choices else None
    if delta:
        print(delta, end="", flush=True)

try:
    e = client.embeddings.create(model="deepseek-embedding", input="测试")
    print("embedding 维度:", len(e.data[0].embedding))
except Exception as ex:
    print("没有 embedding 接口 →", type(ex).__name__, str(ex)[:120])
