"""
Database Ingestion
Reads cleaned dataset from Stage 1 (`exoplanets_processed.csv`),
normalizes into relational entities (System, Star, Planet, Discovery),
"""
from __future__ import annotations

import logging
import math
import time
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src import fields
from src import config
from src.database.connection import SessionLocal, init_db
from src.database.models import Discovery, Planet, Star, System

logger = logging.getLogger(__name__)


def _sanitize_val(val: Any) -> Any:
    """Convert pandas NaN, NaT, and float('nan') to Python None."""
    if val is None:
        return None
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    if pd.isna(val):
        return None
    return val


def _values(row: pd.Series, entity: str, model: type) -> dict[str, Any]:
    # Stored attributes of one entity from a CSV row, driven by the field table and coerced to the column type.
    out: dict[str, Any] = {}
    for f in fields.ingested(entity):
        column = model.__table__.columns[f.attr]
        value = _sanitize_val(row.get(f.col))
        kind = column.type.python_type
        if kind is bool:
            value = value == 1
        elif kind is int:
            default = column.default.arg if column.default is not None else None
            value = int(value) if value else default
        elif kind is str and value:
            value = str(value)
        elif kind is str:
            value = None
        out[f.attr] = value
    return out


def _process_dataframe(df: pd.DataFrame, db: Session, batch_size: int = 500) -> dict[str, int]:
    """
    Parse DataFrame records and insert into relational models.
    """
    # Preload existing rows once; each CSV row then upserts against these dictionaries (no per-row queries).
    systems_cache: Dict[str, System] = {s.name: s for s in db.scalars(select(System))}
    stars_cache: Dict[str, Star] = {s.name: s for s in db.scalars(select(Star))}
    planets_cache: Dict[str, Planet] = {p.name: p for p in db.scalars(select(Planet))}
    discoveries_cache: Dict[int, Discovery] = {d.planet_id: d for d in db.scalars(select(Discovery))}
    updated_systems: set[str] = set()  # systems/stars are refreshed once per run, from their first row
    updated_stars: set[str] = set()

    total_rows = len(df)
    logger.info(f"Starting ingestion of {total_rows} records into database...")

    for idx, row in df.iterrows():

        # 1. System entity
        sys_name = _sanitize_val(row.get("sy_name")) or _sanitize_val(row.get("hostname")) or _sanitize_val(row.get("pl_name"))
        if not sys_name:
            continue

        system = systems_cache.get(sys_name)
        if system is None:
            system = System(name=sys_name, **_values(row, "system", System))
            db.add(system)
            db.flush()
            systems_cache[sys_name] = system
        elif sys_name not in updated_systems:
            for attr, value in _values(row, "system", System).items():
                setattr(system, attr, value)
        updated_systems.add(sys_name)

        # 2. Host Star entity
        star_name = _sanitize_val(row.get("hostname")) or sys_name
        star = stars_cache.get(star_name)
        if star is None:
            star = Star(system_id=system.id, name=star_name, **_values(row, "star", Star))
            db.add(star)
            db.flush()
            stars_cache[star_name] = star
        elif star_name not in updated_stars:
            star.system_id = system.id
            for attr, value in _values(row, "star", Star).items():
                setattr(star, attr, value)
        updated_stars.add(star_name)

        # 3. Planet entity
        pl_name = _sanitize_val(row.get("pl_name"))
        if not pl_name:
            continue

        planet = planets_cache.get(pl_name)
        if planet is None:
            planet = planets_cache[pl_name] = Planet(name=pl_name)
            db.add(planet)
        planet.system_id = system.id
        planet.star_id = star.id
        for attr, value in _values(row, "planet", Planet).items():
            setattr(planet, attr, value)
        # Density: published value, otherwise the pipeline-computed one.
        planet.density_g_cm3 = _sanitize_val(row.get("pl_dens")) or _sanitize_val(row.get("calc_density"))

        db.flush()

        # 4. Discovery entity (1-to-1 with Planet)
        disc = discoveries_cache.get(planet.id)
        if disc is None:
            disc = discoveries_cache[planet.id] = Discovery(planet_id=planet.id)
            db.add(disc)
        for attr, value in _values(row, "discovery", Discovery).items():
            setattr(disc, attr, value)
        disc.discovery_method = disc.discovery_method or "Unknown"

        if idx > 0 and idx % batch_size == 0:
            db.commit()
            logger.info(f"Ingested {idx}/{total_rows} rows...")

    db.commit()
    logger.info("Ingestion transaction committed successfully.")

    return {
        "rows_processed": total_rows,
        "systems_count": db.scalar(select(func.count(System.id))),
        "stars_count": db.scalar(select(func.count(Star.id))),
        "planets_count": db.scalar(select(func.count(Planet.id))),
        "discoveries_count": db.scalar(select(func.count(Discovery.id))),
    }


def ingest_from_csv(
    csv_path: Optional[Path | str] = None,
    db: Optional[Session] = None,
    batch_size: int = 500,
) -> dict[str, Any]:
    """
    Ingest exoplanet CSV dataset into the relational database.
    """
    start_time = time.time()
    source_file = Path(csv_path or config.PROCESSED_PLANETS_FILE)

    if not source_file.exists():
        raise FileNotFoundError(
            f"Ingestion source file not found at: {source_file}. "
            f"Run 'python run_pipeline.py' first to acquire and process the data."
        )

    logger.info(f"Loading data for ingestion from: {source_file}")
    df = pd.read_csv(source_file, low_memory=False)
    logger.info(f"Read {len(df)} rows to ingest into relational database.")

    should_close_session = False
    if db is None:
        db = SessionLocal()
        should_close_session = True

    # Initialize tables if necessary
    init_db()

    try:
        stats = _process_dataframe(df=df, db=db, batch_size=batch_size)
        elapsed = round(time.time() - start_time, 2)
        stats["elapsed_seconds"] = elapsed
        logger.info(
            f"Ingestion finished in {elapsed}s: {stats['systems_count']} systems, "
            f"{stats['stars_count']} stars, {stats['planets_count']} planets, "
            f"{stats['discoveries_count']} discoveries."
        )
        return stats
    finally:
        if should_close_session:
            db.close()

