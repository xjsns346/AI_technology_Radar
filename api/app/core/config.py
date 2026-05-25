from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── App ──
    app_name: str = "Tech Radar"
    app_version: str = "0.1.0"
    debug: bool = True

    # ── Database ──
    database_url: str = "postgresql+asyncpg://radar:radar@localhost:5432/tech_radar"

    # ── Redis ──
    redis_url: str = "redis://localhost:6379/0"

    # ── LLM ──
    llm_provider: str = "deepseek"
    llm_api_key: str = ""
    llm_model_chat: str = "deepseek-chat"
    llm_model_reasoner: str = "deepseek-reasoner"
    llm_base_url: str = "https://api.deepseek.com/v1"

    # ── Embedding ──
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536

    # ── Scheduler ──
    scheduler_enabled: bool = True
    scheduler_interval_minutes: int = 60

    # ── Collector ──
    collector_user_agent: str = "TechRadar/0.1"
    collector_timeout_seconds: int = 30
    collector_max_articles_per_source: int = 50

    # ── Normalizer ──
    dedup_redis_ttl_days: int = 30
    dedup_exact_fields: list[str] = ["url", "content_hash"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
