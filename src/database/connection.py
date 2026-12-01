"""
Database session management, engine creation, and dependency injection.
"""
from __future__ import annotations

from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from src.config import settings

engine = create_engine( # home base of connection between database (postgres) and application (sqlalchemy)
    settings.DATABASE_URL,
    pool_pre_ping=True,
    echo=settings.DEBUG,
)

SessionLocal = sessionmaker( # factory that is used to instantiate sessions (connections)
    autocommit=False,
    autoflush=False,
    bind=engine,
)

def get_db() -> Generator[Session, None, None]: # session-context provided for each api request
    db = SessionLocal()
    try:
        yield db # pass session to request handler
    finally:
        db.close() # ensure session is closed after use

def init_db() -> None: # initialize databases from predefined models
    from src.database.models import Base

    Base.metadata.create_all(bind=engine)

def reset_db() -> None:  # drop and recreate every table (data is reproducible from NASA)
    from src.database.models import Base

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
