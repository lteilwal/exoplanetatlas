"""
Settings (environment / .env) and fixed constants for Exoplanet Atlas.

NASA table: `pscomppars` (Planetary Systems Composite Parameters)
Source: https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html
"""
import logging
import sys
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    PROJECT_NAME: str = "Exoplanet Atlas"
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DESCRIPTION: str = "Exoplanet Atlas API"

    HOST: str = "127.0.0.1"
    PORT: int = 8000
    DEBUG: bool = False

    CORS_ORIGINS: list[str] = []

    DATABASE_URL: str

    # AI Q&A. LLM_PROVIDER: "cloud" (OpenAI-compatible API such as Groq) or "ollama" (local).
    LLM_PROVIDER: str = "cloud"
    LLM_BASE_URL: str = "https://api.groq.com/openai/v1"
    LLM_API_KEY: SecretStr = SecretStr("")  # never printed or logged
    LLM_TIMEOUT_SECONDS: float = 60.0  # cloud request timeout (per read, so also the streaming idle timeout)
    LLM_MAX_OUTPUT_TOKENS: int | None = None  # optional cost guard; reasoning models count reasoning tokens too
    # Prices in USD per million tokens, e.g. {"openai/gpt-oss-20b": {"input_per_mtok": 0.1, "output_per_mtok": 0.5}}
    LLM_PRICING: dict[str, dict[str, float]] = {}
    LLM_USAGE_LOG_FILE: str = "logs/llm_usage.jsonl"  # relative to the repo root; empty = log line only
    AI_RELEVANCE_CHECK: bool = True  # classify questions first; unrelated ones get a fixed reply
    AI_TOOLS_ENABLED: bool = False  # let the model request one round of validated MCP tool calls
    LLM_MODEL: str = ""  # cloud model id, e.g. openai/gpt-oss-20b
    OLLAMA_MODEL: str = "qwen3:8b"
    OLLAMA_HOST: str = ""  # empty = Ollama default (http://localhost:11434)
    OLLAMA_NUM_CTX: int = 8192  # context window; Ollama defaults to 4096, too small for record + definitions

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

# Directories and data files
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
LOGS_DIR: Path = PROJECT_ROOT / "logs"

RAW_CSV_FILE: Path = RAW_DATA_DIR / "exoplanets_raw.csv"
PROCESSED_PLANETS_FILE: Path = PROCESSED_DATA_DIR / "exoplanets_processed.csv"
PROCESSED_METADATA_FILE: Path = PROCESSED_DATA_DIR / "exoplanets_metadata.json"
DATA_DICTIONARY_FILE: Path = PROJECT_ROOT / "data_dictionary.json"
LOG_FILE: Path = LOGS_DIR / "exoplanet_pipeline.log"

# NASA TAP service
NASA_TAP_URL: str = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
DEFAULT_TABLE: str = "pscomppars"  # 1 composite row per confirmed planet
HTTP_USER_AGENT: str = "ExoplanetAtlas-Pipeline/1.0 (NASA-TAP-Client)"
HTTP_TIMEOUT_SECONDS: int = 120
HTTP_RETRIES: int = 3
HTTP_BACKOFF_SECONDS: float = 3.0

# Logging
LOG_LEVEL: str = "INFO"
LOG_FORMAT: str = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
LOG_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"


def ensure_directories() -> None:
    """Create data and log directories if not already present."""
    for directory in (DATA_DIR, RAW_DATA_DIR, PROCESSED_DATA_DIR, LOGS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def configure_logging(level: str = LOG_LEVEL, log_to_file: bool = False) -> None:
    """Single logging setup for every entry point. Safe to call more than once."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if root.handlers:
        return
    formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_to_file:
        ensure_directories()
        handlers.append(logging.FileHandler(LOG_FILE, encoding="utf-8"))
    for handler in handlers:
        handler.setFormatter(formatter)
        root.addHandler(handler)
