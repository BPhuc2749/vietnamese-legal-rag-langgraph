from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # =========================
    # API Keys
    # =========================
    google_api_key: str

    # =========================
    # Models
    # =========================
    llm_model: str = "gemini-3.1-flash-lite"
    embedding_model: str = "bkai-foundation-models/vietnamese-bi-encoder"
    embedding_device: str | None = None
    reranker_model: str = "ms-marco-MultiBERT-L-12"
    # Retrieval
    retrieval_top_k: int = Field(default=8, ge=1)  # Per source.
    context_top_k: int = Field(default=8, ge=1)  # After combined reranking.
    retrieval_workers: int = Field(default=1, ge=1, le=2)

    # =========================
    # Chunking
    # =========================

    unit_threshold: int = 2500
    chunk_size: int = 1300
    chunk_overlap: int = 150

    # =========================
    # Paths
    # =========================
    vector_store_path: str = "vector_store"
    raw_data_path: str = "data/raw"
    processed_data_path: str = "data/processed"
    upload_path: str = "data/uploads"

    # =========================
    # Logging
    # =========================
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
