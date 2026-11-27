"""
Configuration constants for the Exoplanet Atlas data acquisition pipeline.

Table: `pscomppars` (Planetary Systems Composite Parameters)
Source: https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html
"""
from pathlib import Path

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

    PROCESSED_CSV_PATH: str = str(
        PROJECT_ROOT / "data" / "processed" / "exoplanets_processed.csv"
    )
    RAW_CSV_PATH: str = str(
        PROJECT_ROOT / "data" / "raw" / "exoplanets_raw.csv"
    )

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

settings = Settings()
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
LOGS_DIR: Path = PROJECT_ROOT / "logs"
DOCS_DIR: Path = PROJECT_ROOT / "docs"

# Target Data Files
RAW_CSV_FILE: Path = RAW_DATA_DIR / "exoplanets_raw.csv"
PROCESSED_PLANETS_FILE: Path = PROCESSED_DATA_DIR / "exoplanets_processed.csv"
PROCESSED_METADATA_FILE: Path = PROCESSED_DATA_DIR / "exoplanets_metadata.json"
DATA_DICTIONARY_FILE: Path = PROJECT_ROOT / "data_dictionary.json"
LOG_FILE: Path = LOGS_DIR / "exoplanet_pipeline.log"

# TAP Service Configuration
NASA_TAP_URL: str = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
DEFAULT_TABLE: str = "pscomppars" # 1 composite row per confirmed planet

# HTTP User-Agent for polite API requests
HTTP_USER_AGENT: str = "ExoplanetAtlas-Pipeline/1.0 (NASA-TAP-Client)"

# HTTP Settings
HTTP_TIMEOUT_SECONDS: int = 120
HTTP_RETRIES: int = 3
HTTP_BACKOFF_SECONDS: float = 3.0

# Logging Configuration
LOG_LEVEL: str = "INFO"
LOG_FORMAT: str = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
LOG_DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"

# Full table query (all 700+ raw columns)
DEFAULT_FULL_QUERY: str = f"SELECT * FROM {DEFAULT_TABLE} ORDER BY pl_name"

# Table default query
DEFAULT_QUERY: str = DEFAULT_FULL_QUERY


def ensure_directories() -> None:
    """Create data, logs, and docs directories on disk if not already present."""
    for directory in (DATA_DIR, RAW_DATA_DIR, PROCESSED_DATA_DIR, LOGS_DIR, DOCS_DIR):
        directory.mkdir(parents=True, exist_ok=True)