"""验证 embedding 方案：本地 bge-small-zh-v1.5 能不能跑、维度多少、语义是否合理。

为什么要这个脚本：
    DeepSeek 只提供 chat 模型，没有 embeddings 接口（实测 404）。
    所以 RAG 的"向量化"这一半要自己解决——优先本地模型：
      - sentence-transformers：PyTorch 版，生态最全
      - fastembed：ONNX 版，体积小、启动快（备选）

用法：
    uv run python scripts/check_embedding.py

期望输出（成功时）：
    后端：sentence-transformers
    模型：BAAI/bge-small-zh-v1.5
    维度：512                      ← 建表时 Vector(512) 要用这个数
    编码 5 条耗时：~15 ms/条
    相似度：
      猫 vs 小猫           0.8x   ← 应该高
      猫 vs 数据库          0.2x   ← 应该低
      缓存 vs Redis        0.7x   ← 应该高
"""

from __future__ import annotations

import sys

# Windows 控制台默认 GBK，中文/符号可能直接抛 UnicodeEncodeError
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')



import os
import time
from pathlib import Path

# ---- 在 import 任何 HF 相关库之前设置环境变量（顺序很重要）----
# 1) 缓存目录放到项目内：默认的 ~/.cache/huggingface 在部分环境里没写权限
REPO_ROOT = Path(__file__).resolve().parents[1]
HF_HOME = REPO_ROOT / ".hf-cache"
HF_HOME.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("HF_HOME", str(HF_HOME))
os.environ.setdefault("HF_HUB_CACHE", str(HF_HOME / "hub"))
# 2) 国内下载走镜像（直连 huggingface 常超时；有代理可自行改回官方地址）
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

print(f"HF_HOME = {os.environ['HF_HOME']}")
print(f"HF_ENDPOINT = {os.environ['HF_ENDPOINT']}")

SENTENCES = [
    "我喜欢猫",
    "我养了一只小猫",
    "今天学习数据库索引",
    "Redis 是一个内存缓存",
    "缓存可以显著降低数据库压力",
]

PAIRS = [
    ("猫 vs 小猫（近义，应该高）", 0, 1),
    ("猫 vs 数据库（无关，应该低）", 0, 2),
    ("缓存 vs Redis（相关，应该高）", 3, 4),
]


def cosine(a, b) -> float:
    """余弦相似度：点积 / 模长乘积。"""
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


def try_sentence_transformers():
    """返回 (模型名, 编码函数) 或 None。"""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None

    name = "BAAI/bge-small-zh-v1.5"
    print(f"正在加载模型：{name}（首次会下载约 100MB，之后离线可用）……")
    model = SentenceTransformer(name)

    def encode(texts: list[str]) -> list[list[float]]:
        # normalize_embeddings=True：输出已归一化，余弦相似度 = 点积
        return model.encode(texts, normalize_embeddings=True).tolist()

    return "sentence-transformers", name, encode


def try_fastembed():
    """备选：ONNX 版，不依赖 torch。"""
    try:
        from fastembed import TextEmbedding
    except ImportError:
        return None

    name = "BAAI/bge-small-zh-v1.5"
    print(f"正在加载模型（fastembed）：{name}……")
    model = TextEmbedding(model_name=name)

    def encode(texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in model.embed(texts)]

    return "fastembed", name, encode


def main() -> None:
    backend = try_sentence_transformers() or try_fastembed()

    if backend is None:
        print("[FAIL] 两个后端都没装。二选一：")
        print("   uv add sentence-transformers    # PyTorch 版（推荐，生态全）")
        print("   uv add fastembed                # ONNX 版（更轻，备选）")
        return

    kind, name, encode = backend
    print(f"后端：{kind}")
    print(f"模型：{name}")

    t0 = time.perf_counter()
    vectors = encode(SENTENCES)
    elapsed = (time.perf_counter() - t0) * 1000 / len(SENTENCES)

    dim = len(vectors[0])
    print(f"维度：{dim}          ← 建表时 Vector({dim}) 要用这个数")
    print(f"编码 {len(SENTENCES)} 条耗时：约 {elapsed:.1f} ms/条（CPU）")

    print("相似度：")
    for label, i, j in PAIRS:
        print(f"  {label:<28} {cosine(vectors[i], vectors[j]):.3f}")

    # 粗判：语义相近的应该明显高于无关的
    near = cosine(vectors[0], vectors[1])
    far = cosine(vectors[0], vectors[2])
    print()
    if near > far + 0.15:
        print("[OK] 语义区分度正常（近义 > 无关）")
    else:
        print("[WARN] 区分度异常，检查模型是否加载正确")


if __name__ == "__main__":
    main()
