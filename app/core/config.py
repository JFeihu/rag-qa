"""配置：全部从环境变量 / .env 读取（pydantic-settings）。"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# ---- HuggingFace 环境变量：必须在 import sentence_transformers 之前设置 ----
# 1) 缓存放项目内：默认的 ~/.cache/huggingface 在部分 Windows 环境没有写权限
# 2) 国内走镜像：直连 huggingface.co 经常超时
# 放在 config 模块顶层，任何用到模型的地方（embedding / 脚本 / 测试）只要 import 了
# settings 就已经生效，不用各自操心。
_HF_HOME = Path(__file__).resolve().parents[2] / ".hf-cache"
os.environ.setdefault("HF_HOME", str(_HF_HOME))
os.environ.setdefault("HF_HUB_CACHE", str(_HF_HOME / "hub"))
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "RAG QA"
    debug: bool = True

    # 数据库（pgvector 镜像：pgvector/pgvector:pg16）
    database_url: str = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/rag"

    # LLM（生成侧）
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-chat"
    llm_max_tokens: int = 512
    llm_timeout: float = 60.0
    llm_max_retries: int = 2

    # Embedding（检索侧，本地）
    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    embedding_dim: int = 512  # 实测：bge-small-zh-v1.5 = 512


settings = Settings()
