# Shared test fixtures. Tests never touch the configured PostgreSQL database.
import os

os.environ["DATABASE_URL"] = "sqlite://"  # must be set before any src import

import math

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database.models import Base

NAN = math.nan

# Three planets in two systems, using NASA pscomppars column names.
RAW_ROWS = [
    {
        "pl_name": "TRAPPIST-1 b", "pl_letter": "b", "hostname": "TRAPPIST-1", "sy_name": "TRAPPIST-1",
        "pl_controv_flag": 0, "tran_flag": 1, "rv_flag": 0, "ttv_flag": 1,
        "pl_orbper": 1.51, "pl_orbsmax": 0.0115, "pl_orbeccen": 0.006, "pl_orbincl": 89.7,
        "pl_rade": 1.116, "pl_radj": 0.0996, "pl_masse": 1.374, "pl_bmasse": 1.374, "pl_bmassprov": "Mass",
        "pl_dens": 5.425, "pl_eqt": 400.0, "pl_insol": 4.15, "pl_trandur": 0.6, "pl_trandep": 0.7,
        "st_spectype": "M8V", "st_teff": 2566.0, "st_rad": 0.119, "st_mass": 0.0898, "st_met": 0.05,
        "st_lum": -3.26, "gaia_dr3_id": "Gaia DR3 2635476908753563008",
        "ra": 346.62, "dec": -5.04, "sy_dist": 12.43, "sy_snum": 1, "sy_pnum": 7, "sy_mnum": 0, "cb_flag": 0,
        "sy_vmag": 18.8, "sy_kmag": 10.3, "sy_kepmag": 16.2, "sy_gaiamag": 15.6,
        "discoverymethod": "Transit", "disc_year": 2016, "disc_facility": "TRAPPIST",
        "disc_locale": "Ground", "disc_pubdate": "2016-05", "disc_refname": "Gillon et al. 2016",
    },
    {
        "pl_name": "TRAPPIST-1 e", "pl_letter": "e", "hostname": "TRAPPIST-1", "sy_name": "TRAPPIST-1",
        "pl_controv_flag": 0, "tran_flag": 1, "rv_flag": 0, "ttv_flag": 1,
        "pl_orbper": 6.1, "pl_orbsmax": 0.029, "pl_orbeccen": 0.005, "pl_orbincl": 89.8,
        "pl_rade": 0.92, "pl_radj": 0.082, "pl_masse": 0.692, "pl_bmasse": 0.692, "pl_bmassprov": "Mass",
        "pl_dens": 4.89, "pl_eqt": 250.0, "pl_insol": 0.66,
        "st_spectype": "M8V", "st_teff": 2566.0, "st_rad": 0.119, "st_mass": 0.0898, "st_met": 0.05,
        "st_lum": -3.26, "gaia_dr3_id": "Gaia DR3 2635476908753563008",
        "ra": 346.62, "dec": -5.04, "sy_dist": 12.43, "sy_snum": 1, "sy_pnum": 7, "sy_mnum": 0, "cb_flag": 0,
        "sy_vmag": 18.8, "sy_kmag": 10.3, "sy_kepmag": 16.2, "sy_gaiamag": 15.6,
        "discoverymethod": "Transit", "disc_year": 2017, "disc_facility": "Spitzer Space Telescope",
        "disc_locale": "Space", "disc_pubdate": "2017-02", "disc_refname": "Gillon et al. 2017",
    },
    {
        "pl_name": "Kepler-22 b", "pl_letter": "b", "hostname": "Kepler-22", "sy_name": "Kepler-22",
        "pl_controv_flag": 0, "tran_flag": 1, "rv_flag": 1,
        "pl_orbper": 289.86, "pl_orbsmax": 0.812, "pl_orbeccen": NAN,
        "pl_rade": 2.1, "pl_radj": 0.187, "pl_masse": NAN, "pl_bmasse": 9.1, "pl_bmassprov": "Msini",
        "pl_dens": NAN, "pl_eqt": 279.0, "pl_insol": 1.4,
        "st_spectype": "G5V", "st_teff": 5596.0, "st_rad": 0.98, "st_mass": 0.97, "st_met": -0.29,
        "ra": 289.22, "dec": 47.88, "sy_dist": 190.0, "sy_snum": 1, "sy_pnum": 1, "sy_mnum": 0, "cb_flag": 0,
        "sy_vmag": 11.7, "sy_kmag": 10.15, "sy_kepmag": 11.66,
        "discoverymethod": "Transit", "disc_year": 2011, "disc_facility": "Kepler",
        "disc_locale": "Space", "disc_pubdate": "2012-02", "disc_refname": "Borucki et al. 2012",
    },
]


@pytest.fixture
def raw_df() -> pd.DataFrame:
    return pd.DataFrame(RAW_ROWS)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def processed_csv(raw_df, tmp_path):
    # Raw rows -> pipeline processing -> CSV on disk, as the real load step reads it.
    from src.pipeline.processing import clean_dataframe

    df, _ = clean_dataframe(raw_df)
    path = tmp_path / "processed.csv"
    df.to_csv(path, index=False)
    return path


@pytest.fixture
def loaded_db(db_session, processed_csv):
    from src.database.ingestion import ingest_from_csv

    ingest_from_csv(csv_path=processed_csv, db=db_session)
    return db_session


@pytest.fixture(autouse=True)
def _ai_test_defaults(monkeypatch):
    # AI behaviour must not depend on the developer's .env: no relevance call, no tools, no usage log file.
    from src.config import settings

    for key, value in dict(AI_RELEVANCE_CHECK=False, AI_TOOLS_ENABLED=False, LLM_USAGE_LOG_FILE="",
                           LLM_PRICING={}, LLM_MAX_OUTPUT_TOKENS=None).items():
        monkeypatch.setattr(settings, key, value)
