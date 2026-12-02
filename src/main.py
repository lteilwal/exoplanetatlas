# Exoplanet Atlas REST API application entrypoint.
from __future__ import annotations
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api import api_router
from src.config import configure_logging, settings
from src.ai import providers
from src.database.connection import init_db

configure_logging()
logger = logging.getLogger("exoplanet_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context for initialization and teardown."""
    logger.info("Initializing Exoplanet Atlas API...")
    init_db()
    ai = providers.describe()
    if ai["configured"]:
        logger.info("AI provider: %s (model=%s)", ai["provider"], ai["model"])
    else:
        logger.warning(
            "AI provider '%s' is not configured; Q&A will return an error message "
            "(check LLM_PROVIDER, LLM_API_KEY, LLM_MODEL).", ai["provider"]
        )
    yield
    logger.info("Exoplanet Atlas API shutting down.")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=settings.DESCRIPTION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/", tags=["Root"], summary="Root Status")
def root():
    """Root info endpoint."""
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "ONLINE",
        "docs_url": "/docs",
        "api_v1_prefix": settings.API_V1_STR,
    }

