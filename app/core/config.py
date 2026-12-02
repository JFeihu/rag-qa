"""配置：全部从环境变量 / .env 读取（pydantic-settings）。"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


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
