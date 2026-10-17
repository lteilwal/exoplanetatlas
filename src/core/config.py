# Configuration module for Exoplanet Atlas backend service.
# Reads settings from environment variables and `.env` files using Pydantic Settings.

from __future__ import annotations

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

# Root path of the repository
REPO_ROOT: Path = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    # app settings and environment configuration

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Project metadata
    PROJECT_NAME: str = "Exoplanet Atlas API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DESCRIPTION: str = ("Backend REST API service providing structured access to confirmed exoplanets, "
                        "host stars, and planetary systems based on NASA Exoplanet Archive data.")

    # Server settings
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    DEBUG: bool = False

    # CORS configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8000",
    ]

    DATABASE_URL: str

    # Ingestion source files
    PROCESSED_CSV_PATH: Path = REPO_ROOT / "data" / "processed" / "exoplanets_processed.csv"
    RAW_CSV_PATH: Path = REPO_ROOT / "data" / "raw" / "exoplanets_raw.csv"

    # Pagination limits
    DEFAULT_PAGE_SIZE: int = 24
    MAX_PAGE_SIZE: int = 100

settings = Settings()