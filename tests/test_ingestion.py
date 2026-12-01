# Processed CSV -> relational models.
import pandas as pd
import pytest
from sqlalchemy import func, select

from src.database.ingestion import ingest_from_csv
from src.database.models import Discovery, Planet, Star, System


def _planet(db, name):
    return db.scalar(select(Planet).where(Planet.name == name))


def _system(db, name):
    return db.scalar(select(System).where(System.name == name))


def test_counts(db_session, processed_csv):
    stats = ingest_from_csv(csv_path=processed_csv, db=db_session)
    assert stats["rows_processed"] == 3
    assert (stats["systems_count"], stats["stars_count"]) == (2, 2)
    assert (stats["planets_count"], stats["discoveries_count"]) == (3, 3)


def test_planet_star_discovery_mapping(loaded_db):
    p = _planet(loaded_db, "TRAPPIST-1 e")
    assert p.system.name == "TRAPPIST-1" and p.star.name == "TRAPPIST-1"
    assert p.planet_letter == "e" and p.is_controversial is False
    assert p.orbital_period_days == pytest.approx(6.1)
    assert p.semi_major_axis_au == pytest.approx(0.029)
    assert p.radius_earth == pytest.approx(0.92)
    assert p.mass_earth == pytest.approx(0.692) and p.best_mass_earth == pytest.approx(0.692)
    assert p.mass_provenance == "Mass"
    assert p.equilibrium_temp_k == pytest.approx(250.0) and p.insolation_earth == pytest.approx(0.66)
    assert (p.tran_flag, p.rv_flag, p.ttv_flag, p.ima_flag) == (True, False, True, False)
    assert p.planet_class == "Terrestrial"
    assert p.habitability_zone_est == "Conservative Habitable Zone"

    d = p.discovery
    assert (d.discovery_method, d.discovery_year) == ("Transit", 2017)
    assert d.discovery_facility == "Spitzer Space Telescope" and d.discovery_locale == "Space"
    assert d.publication_date == "2017-02" and d.reference_name == "Gillon et al. 2017"

    s = p.star
    assert s.spectral_type == "M8V" and s.effective_temp_k == pytest.approx(2566.0)
    assert s.mass_solar == pytest.approx(0.0898) and s.luminosity_log_solar == pytest.approx(-3.26)
    assert s.gaia_dr3_id == "Gaia DR3 2635476908753563008"


def test_system_mapping(loaded_db):
    s = _system(loaded_db, "TRAPPIST-1")
    assert s.distance_pc == pytest.approx(12.43)
    assert (s.ra, s.dec) == (pytest.approx(346.62), pytest.approx(-5.04))
    assert (s.star_count, s.planet_count, s.moon_count) == (1, 7, 0)
    assert s.is_circumbinary is False
    assert s.v_mag == pytest.approx(18.8) and s.k_mag == pytest.approx(10.3)
    assert s.gaia_mag == pytest.approx(15.6)


def test_kepler_magnitude_uses_kepler_band(loaded_db):
    assert _system(loaded_db, "TRAPPIST-1").kepler_mag == pytest.approx(16.2)


def test_density_falls_back_to_calculated(loaded_db):
    assert _planet(loaded_db, "TRAPPIST-1 b").density_g_cm3 == pytest.approx(5.425)
    expected = round(5.514 * 9.1 / 2.1 ** 3, 3)
    assert _planet(loaded_db, "Kepler-22 b").density_g_cm3 == pytest.approx(expected)


def test_reingest_is_idempotent(loaded_db, processed_csv):
    stats = ingest_from_csv(csv_path=processed_csv, db=loaded_db)
    assert (stats["systems_count"], stats["planets_count"], stats["discoveries_count"]) == (2, 3, 3)
    assert loaded_db.scalar(select(func.count(Star.id))) == 2


def test_reingest_updates_planets(loaded_db, processed_csv):
    df = pd.read_csv(processed_csv)
    df.loc[df["pl_name"] == "TRAPPIST-1 e", "pl_orbper"] = 6.2
    df.loc[df["pl_name"] == "TRAPPIST-1 e", "disc_year"] = 2018
    df.to_csv(processed_csv, index=False)
    ingest_from_csv(csv_path=processed_csv, db=loaded_db)
    p = _planet(loaded_db, "TRAPPIST-1 e")
    assert p.orbital_period_days == pytest.approx(6.2)
    assert p.discovery.discovery_year == 2018


def test_reingest_updates_systems_and_stars(loaded_db, processed_csv):
    df = pd.read_csv(processed_csv)
    df.loc[df["sy_name"] == "TRAPPIST-1", "sy_dist"] = 12.5
    df.loc[df["hostname"] == "TRAPPIST-1", "st_teff"] = 2600.0
    df.to_csv(processed_csv, index=False)
    ingest_from_csv(csv_path=processed_csv, db=loaded_db)
    loaded_db.expire_all()
    assert _system(loaded_db, "TRAPPIST-1").distance_pc == pytest.approx(12.5)
    assert loaded_db.scalar(select(Star).where(Star.name == "TRAPPIST-1")).effective_temp_k == pytest.approx(2600.0)


def test_missing_default_csv_raises_file_not_found(monkeypatch, tmp_path):
    import src.database.ingestion as ingestion

    monkeypatch.setattr(ingestion.config, "PROCESSED_PLANETS_FILE", tmp_path / "missing.csv")
    with pytest.raises(FileNotFoundError):
        ingestion.ingest_from_csv()


def test_discoveries_are_one_per_planet(loaded_db):
    assert loaded_db.scalar(select(func.count(Discovery.id))) == 3


def test_reingest_is_idempotent(loaded_db, processed_csv):
    stats = ingest_from_csv(csv_path=processed_csv, db=loaded_db)
    assert (stats["systems_count"], stats["stars_count"], stats["planets_count"], stats["discoveries_count"]) == (2, 2, 3, 3)


def test_reingest_repairs_stale_kepler_mag(loaded_db, processed_csv):
    # Simulates the old mapping bug: kepler_mag copied from k_mag. Re-loading must repair it in place.
    system = _system(loaded_db, "TRAPPIST-1")
    system.kepler_mag = system.k_mag
    loaded_db.commit()
    assert system.kepler_mag == pytest.approx(10.3)

    ingest_from_csv(csv_path=processed_csv, db=loaded_db)
    loaded_db.expire_all()
    system = _system(loaded_db, "TRAPPIST-1")
    assert system.kepler_mag == pytest.approx(16.2) and system.k_mag == pytest.approx(10.3)
    assert loaded_db.scalar(select(func.count(System.id))) == 2


def test_reingest_keeps_planets_missing_from_csv(loaded_db, processed_csv):
    df = pd.read_csv(processed_csv)
    df[df["pl_name"] != "Kepler-22 b"].to_csv(processed_csv, index=False)
    stats = ingest_from_csv(csv_path=processed_csv, db=loaded_db)
    assert stats["planets_count"] == 3  # nothing is deleted
