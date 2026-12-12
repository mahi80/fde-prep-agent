from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://prep:prep@localhost:5432/prep"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    embed_dim: int = 384
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_api_key: str = ""
    llm_model: str = "openrouter/auto"
    corpus_dir: str = "corpus"
    top_k: int = 8
    history_messages: int = 8


@lru_cache
def get_settings() -> Settings:
    return Settings()
