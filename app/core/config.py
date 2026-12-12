import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


def _get_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw.strip()) if raw and raw.strip() else default


def _get_float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw.strip()) if raw and raw.strip() else default


def _get_cors_origins(name: str, default: str) -> tuple[str, ...]:
    raw = os.getenv(name)
    source = raw if raw and raw.strip() else default
    return tuple(o.strip().rstrip("/") for o in source.split(",") if o.strip())


@dataclass(frozen=True)
class Settings:
    database_url: str
    ollama_base_url: str
    embedding_model: str
    embedding_dim: int
    llm_model: str
    ollama_timeout_seconds: float
    llm_temperature: float
    max_zip_mb: int
    max_file_count: int
    storage_dir: str
    cors_origins: tuple[str, ...]


def load_settings() -> Settings:
    database_url = (os.getenv("DATABASE_URL") or "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is not set.")

    return Settings(
        database_url=database_url,
        ollama_base_url=(os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434")
        .strip()
        .rstrip("/"),
        embedding_model=(
            os.getenv("EMBEDDING_MODEL") or "qwen3-embedding:0.6b"
        ).strip(),
        embedding_dim=_get_int_env("EMBEDDING_DIM", 768),
        llm_model=(os.getenv("LLM_MODEL") or "qwen2.5-coder:7b").strip(),
        ollama_timeout_seconds=_get_float_env("OLLAMA_TIMEOUT_SECONDS", 180.0),
        llm_temperature=_get_float_env("LLM_TEMPERATURE", 0.15),
        max_zip_mb=_get_int_env("MAX_ZIP_MB", 50),
        max_file_count=_get_int_env("MAX_FILE_COUNT", 1500),
        storage_dir=(os.getenv("STORAGE_DIR") or "storage").strip(),
        cors_origins=_get_cors_origins("CORS_ORIGINS", DEFAULT_CORS_ORIGINS),
    )


settings = load_settings()
