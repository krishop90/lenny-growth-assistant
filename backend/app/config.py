"""Central configuration. The model provider is switched here via env only,
so the evaluator can flip Claude <-> local Ollama without touching code."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- LLM provider toggle: "ollama" (local) | "groq" (cloud) | "anthropic" ---
    llm_provider: str = "ollama"

    # Cloud: Groq (OpenAI-compatible)
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-20b"

    # Cloud: Anthropic (optional alternative)
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-5-20250929"

    # Local: Ollama (OpenAI-compatible endpoint lives at {base}/v1)
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_api_key: str = "ollama"  # any non-empty string

    # Database
    database_url: str = "postgresql+psycopg://postgres:postgres@db:5432/lenny"

    # Retrieval
    embedding_model: str = "BAAI/bge-small-en-v1.5"  # 384-dim, CPU
    embedding_dim: int = 384
    rag_top_k: int = 4
    rag_max_distance: float = 0.62  # cosine distance gate; above this = "not in transcripts"
    chunk_tokens: int = 700
    chunk_overlap: int = 100

    # Generation
    max_tokens: int = 2048
    request_timeout: int = 120

    @property
    def is_local(self) -> bool:
        return self.llm_provider.lower() == "ollama"

    def active_model(self, provider: str | None = None) -> str:
        p = (provider or self.llm_provider).lower()
        return {"groq": self.groq_model,
                "anthropic": self.anthropic_model}.get(p, self.ollama_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()
