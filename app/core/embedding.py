"""
    @Author: JH9
    @Time: 2026/12/4
    @Desc: 数据向量化
"""
import os
from pathlib import Path

from app.core.config import settings

# 必须在 import sentence_transformers 之前！
_HF_HOME = Path(__file__).resolve().parents[2] / ".hf-cache"
os.environ.setdefault("HF_HOME", str(_HF_HOME))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


from sentence_transformers import SentenceTransformer
from starlette.concurrency import run_in_threadpool

class Embedder:
    def __init__(self):
        # 初始化时加载模型（为了避免阻塞 FastAPI，通常放在 lifespan 里或后台线程加载）
        self._model = SentenceTransformer(settings.embedding_model)
        self._dim = self._model.get_embedding_dimension()  # 拿到512


    @property
    def dim(self) -> int:                     # 512
        return self._dim

    def encode(self, texts: list[str]) -> list[list[float]]:
        # 批量编码，使用 encode_document （或使用普通的 encode）
        embeddings = self._model.encode_document(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False)
        return embeddings.tolist()


    def encode_one(self, text: str) -> list[float]:
        # 单条编码，通常用与用户的 query（检索）
        embedding = self._model.encode_query(text, normalize_embeddings=True)
        return embedding.tolist()


_embedding: Embedder | None = None

def get_embedder() -> Embedder:
    global _embedding
    if _embedding is None:
        _embedding = Embedder() # 第一次用到时才加载
    return _embedding



# ==========================================
# 在 FastAPI 路由里是怎么用的？（完美异步）
# ==========================================
# from app.core.embedding import get_embedder
# from starlette.concurrency import run_in_threadpool

# @app.post("/search")
# async def search(query: str):
#     embedder = get_embedder()
#     # 必须用 run_in_threadpool 包起来！
#     query_vector = await run_in_threadpool(embedder.encode_query, query)
#     # ... 后续去 pgvector 查库